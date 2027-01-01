# Architecture

This document describes the current architecture of the **HA SignalDuino** Home Assistant custom integration (`ha_signalduino`). It is the developer-facing overview of runtime responsibilities, data flow, extension points, and current boundaries.

## Architectural goals

- Keep the ESPHome component protocol-neutral.
- Represent one physical RF gateway with one Home Assistant config entry.
- Route events primarily by `source_id`.
- Keep protocol definitions declarative where the SIGNALduino/RFFHEM model permits it.
- Separate decoding, payload interpretation, learning, persistence, and entity updates.
- Give each gateway isolated runtime state and distinct device identities.
- Preserve the known capture contracts while accepting only the current canonical persistence schema.

## System data flow

```mermaid
flowchart LR
    CC[CC1101 radio] --> RR[ESPHome remote_receiver]
    RR --> CPP[signalduino_ms C++ component]
    CPP --> EV[esphome.signalduino_ms event]
    EV --> RT[Per-entry receiver pipeline]
    RT --> PARSE[message parser]
    PARSE --> REG[protocol registry and decoder engine]
    REG --> LEARN[learning and approval classification]
    LEARN --> APPROVED{Approved sender?}
    APPROVED -->|No, learning active| CAND[pending candidate]
    APPROVED -->|Yes, event protocol| ENT[event entity]
    APPROVED -->|Yes, payload protocol| PAY[payload hook and runtime listeners]
    PAY --> SENSOR[sensor entities]
```

ESPHome detects and serializes pulse patterns. Home Assistant decides which protocol decoded the pattern, whether the sender is allowed, how payload data is interpreted, and which Home Assistant entities are updated.

## Component boundaries

### ESPHome and the native event API

The 433.92 MHz example uses `remote_receiver` and the local `signalduino_ms` component. The component groups pulse durations, detects clock/sync candidates, serializes `MS`, and emits `esphome.signalduino_ms`.

The dedicated 868.35 MHz example instead configures CC1101 sync/FIFO packet reception. It serializes already byte-aligned data as `MN` and emits the same native event without protocol-specific payload decoding in ESPHome.

The event carries at least:

```text
source_id
message_type
message
gateway_frequency_hz
signalduino_contract_version
```

The contract major version is independent of ESPHome's own version and is optional at the parser boundary for compatibility with existing unversioned nodes. Supported versions are decoded normally; explicitly unsupported versions are rejected and diagnosed before protocol processing. The firmware remains independent of Home Assistant devices, approved senders, protocol identities, and weather payload semantics. The sample `433` and `868` files only provide gateway-specific substitutions.

The 433 MHz `MS` serializer has a second, independent `CV` marker embedded directly by the C++ component. This verifies the actually compiled formatter rather than relying on the copied YAML. The 868 MHz `MN` path has no `signalduino_ms` C++ serializer and therefore uses only the envelope contract.

### Config entries and gateway identity

Each config entry represents exactly one gateway. `source_id` is the routing key and must be unique.

Persisted gateway data includes:

- `source_id`;
- `gateway_frequency_hz`;
- `gateway_can_receive`;
- `gateway_can_transmit`.

`GatewayConfig` normalizes this data into a typed model. Fresh setup writes the current config-entry fields; unsupported legacy entry versions are rejected by `async_migrate_entry` rather than converted.

The config flow stores complete current gateway data and versioned options immediately. Both setup and migration validate the complete entry and reject incomplete or malformed current-version data without filling missing fields from defaults.

A gateway creates one Home Assistant service device with identifier `gateway_<source_id>` before platform entities are set up. Sender devices link to that registry entry through its concrete `via_device_id` and use scoped identifiers:

```text
sender:<source_id>:<device_key>
```

The gateway context is therefore part of sender identity. The same RF protocol and address observed by two gateways create two separate Home Assistant devices.

When an ESPHome native event contains its registry `device_id`, Home Assistant verifies that the device belongs to an `esphome` config entry and links the HA SignalDuino service device to it through `via_device_id`. This does not merge the two devices or persist an ESPHome identifier in the integration config. Missing devices, renamed/offline nodes, and identifiers owned by another integration retain the existing unlinked gateway fallback. Repeated events do not rewrite an identical link.

### Runtime state

`SignalDuinoRuntimeData` is stored in `ConfigEntry.runtime_data`. It owns transient state for exactly one config entry:

- the gateway device-registry ID used by sender `via_device_id` links;
- learning deadline and listeners;
- payload readings and listeners;
- RF diagnostics and listeners;
- platform reload signature;
- recent reception fingerprints.

The integration does not use `hass.data` for active runtime state. On reload, selected state such as learning, payloads, and diagnostics is preserved before the platforms are forwarded again.

### Message parsing

`message.py` is the single Python boundary for parsing SIGNALduino serial messages. It parses `MS`, `MU`, `MC`, and `MN` into `SignalDuinoMessage` and models:

- raw event text;
- source and gateway frequency metadata;
- ESPHome event contract version;
- embedded `signalduino_ms` C++ serializer version for `MS`;
- indexed pulse patterns;
- the pattern sequence in `D`;
- clock and sync pattern indices;
- overflow;
- RSSI when supplied.

Tolerant APIs return `None` for invalid input. Strict APIs raise typed errors with stable error codes. Event parsing also verifies that the declared `message_type` agrees with the raw prefix.

`MU` and `MC` can be parsed and represented, but the current reception pipeline accepts `MS` and byte-aligned `MN`. `MN` is consumed only by registered capture-decoder protocols; `MU` and `MC` still require decoder work before reception is enabled.

### Gateway routing and reception deduplication

`receiver.py` provides the protocol-neutral reception pipeline.

For every config entry, routing happens before full parsing:

1. compare event `source_id` with the configured `source_id`;
2. ignore events for another gateway;
3. parse the event strictly;
4. normalize missing or mismatched event frequency to the configured gateway frequency;
5. suppress a structurally equal reception inside the 400 ms window;
6. run registered decoders in deterministic priority order.

The reception fingerprint is scoped by source ID and message type and excludes transient RSSI. It contains the normalized pattern map, pattern sequence, clock/sync indices, and overflow flag.

This deduplication is deliberately per gateway. Cross-gateway correlation is not performed. See [MULTI_GATEWAY.md](MULTI_GATEWAY.md).

## Protocol architecture

### Protocol specification and registry

`protocols.py` is the source of truth for registered protocols. A `ProtocolSpec` in `protocol_model.py` can describe:

- protocol ID, name, status, and default activation;
- known frequencies and recommended entity roles;
- absolute clock and clock position;
- one, zero, floating, and sync patterns;
- length constraints and padding;
- bit reconstruction and framing metadata;
- decoder priority and supported encodings;
- optional processing hooks.

The registry also drives protocol whitelist labels, encoding-to-role mappings, UI ordering, and decoder order. `known_freqs_hz` is an inclusion boundary: configured gateways can select and decode only protocols that explicitly support their frequency. This also applies to legacy events without reported frequency metadata and to the protocol-0 fallback.

### Generic engine

`protocol_engine.py` implements the common pulse-pair subset:

- clock selection and tolerance checks;
- zero/one pattern matching;
- sync-framed frame extraction;
- reconstruction of repeated frame segments;
- padding and reconstructed-bit handling;
- minimum/maximum bit lengths;
- frame filtering and post-demodulation hooks;
- stable device identity;
- duplicate frame and competing-protocol handling.

Runtime reception tries registered specs in priority order and stops at the first protocol that produces frames. Protocol 0 remains an opt-in compatibility fallback outside the declarative engine.

Protocol-specific identity hooks live in `protocol_hooks.py`. Weather reading models and payload decoders live in `weather0_1.py`, `weather0_4.py`, `weather_wh31.py`, `weather_wh65.py`, and `weather_wh25.py`. The latter three own byte-aligned `MN` payload behavior for protocols 125, 204, and 205. The optional protocol-0 fallback is isolated in `protocol_fallback.py`; these modules are not a shared compatibility layer and return canonical `DecodedFrame` or payload models directly.

The historical collector is removed. Production protocol behavior belongs in the registry, hook, weather, or fallback module that owns it; production imports are package-relative. Test-only timing helpers belong in `tests/helpers.py`.

### Extension hooks

Hooks separate concerns that cannot be represented by timing metadata:

| Hook | Responsibility |
| --- | --- |
| `frame_filter` | Accept or reject a candidate frame before identity/payload processing. |
| `post_demodulation` | Apply protocol-specific conversion, ordering, framing cleanup, or validation. |
| `payload_decoder` | Convert stable bits into temperature, humidity, battery, or similar data. |
| `device_identity` | Select stable address/command fields without mutable measurements or button values. |

A simple protocol should require only a registry definition and capture tests. Hook code should be limited to behavior that is genuinely protocol-specific.

### Current migrated protocols

The runtime uses the registry and generic engine for:

- Protocol 3 / ITv1;
- FreeTec 32.1;
- Protocol 41;
- Weather 0.1;
- Weather 0.4;
- Protocol 125 / Fine Offset WH31 and DP50;
- Protocol 204 / Fine Offset WH24 and WH65A/B;
- Protocol 205 / Fine Offset WH25, WH25A, and WH32B;
- optional Protocol 0 fallback.

Protocol 125 uses a capture decoder for the 868.35 MHz CC1101 FIFO path. It validates the Fine Offset CRC-8 and Sum-8, extracts the first seven protocol bytes from a padded `MN` packet, and selects identity from the sensor ID and channel. The channel is also exposed in Home Assistant device metadata and weather entity attributes. Live two-channel validation is complete, and the stable protocol is enabled by default.

Protocol 204 uses a capture decoder because CC1101 FIFO mode completes sync and packet alignment before Python receives the `MN` frame. Its protocol-local payload hook validates CRC, applies the `WH24_65B` scaling, and selects stable identity from the sensor ID.

Protocol 205 uses one registry entry for Ralf9's 205 and 205.1 payload variants. It validates Sum-8, optionally validates the reversed-nibble bitsum, and exposes temperature, humidity, pressure, and battery through the generic payload path. It is stable and enabled by default after live seven-byte capture validation. The Ralf9 battery-bit polarity remains documented as an open comparison point.

Weather definitions own payload and device-identity hooks. Current migrated definitions do not require post-demodulation hooks.

Weather 0.1 is the exception where RFFHEM framing continues after generic demodulation: `weather0_1.py` preserves the raw bits, applies trailing byte alignment, validates the Mebus checksum, selects the source model branch, and creates a model-aware stable address. This protocol-local payload framing avoids changing the established meaning of `ProtocolSpec.padding_bits` for unrelated protocols.

## Sender processing

After decoding, the integration separates sender discovery from entity updates.

### Learning classification

`learning.py` classifies a `DecodedFrame`:

1. Match an approved sender using its canonical key.
2. If no approval exists, accept the frame only during an active learning window.
3. Store a candidate in `pending_devices` without creating an entity.
4. Notify the user and fire discovery activity for a new candidate.

The active learning path accepts the first valid frame. It does not require repeated observations or a protocol-specific frame count.

The learning deadline is stored as a monotonic in-memory value. It is deliberately bounded but is not designed as a restart-persistent timestamp.

### Approval and persistence

The options flow lets the user:

- select a pending candidate;
- assign a display name;
- choose a permitted role when the protocol permits several roles;
- assign an optional area;
- approve or reject the candidate.

Approvals are stored in `approved_devices` per config entry. Options also store the protocol whitelist, learning duration, pending devices, and schema version.

`migrations.py` validates the current version-4 schema and narrowly upgrades complete 0.3.x version-2 and 0.4.x version-3 options. Each migration replaces exact former release defaults with the current defaults for the persisted gateway frequency; customized whitelists are preserved. Only supported gateway frequencies are accepted. Incomplete options, older config-entry versions, and legacy or ambiguous device records are rejected so that the fresh-install boundary remains deterministic.

Validation uses strict scalar types, supported registry protocol IDs, complete pending/approved records, and canonical device-map keys of the form `<encoding>_<address>`. An accepted persisted sender matches `DecodedFrame.device_key`; setup never repairs or normalizes a partial record.

### Dispatch

Approved frames take one of two paths:

- If the protocol has a `payload_decoder`, the decoded object is published to runtime listeners and sender sensor entities update from that cache.
- Otherwise, the frame is routed to the matching sender event entity.

`event.py` contains orchestration only; it does not know concrete protocol names or implement protocol payload rules. `receiver.py` uses registry hooks for generic dispatch.

## Home Assistant devices and entities

`entities/device_info.py` centralizes `DeviceInfo` creation.

### Gateway entities

Gateway-level entities share the service device:

- learning mode switch;
- learning countdown sensor;
- RF quality sensor;
- RF status sensor;
- gateway activity event entity.

### Sender entities

Approved non-payload senders receive event entities for the configured role, for example doorbell, button, or remote behavior. Approved payload senders receive sensor entities where supported.

Entity classes are separated under `entities/`, while `switch.py`, `event.py`, and `sensor.py` remain thin platform setup and orchestration modules.

Stored area assignments are applied through the Home Assistant device registry rather than encoded in sender identity.

## Diagnostics, reload, and removal

### Diagnostics

`MS` reception diagnostics estimate quality from sync availability, pattern counts, pulse counts, and overflow. This is a structural heuristic, not measured RSSI quality. `MN` FIFO packets use packet diagnostics and do not report a fabricated pulse-quality percentage.

Runtime diagnostics retain the latest status, error, protocol, address, and quality basis. Config-entry diagnostics redact configured and runtime-sensitive identifiers before returning data, including the latest decoded address. Consumers must keep raw addresses, commands, and bit payloads out of logs and persistent diagnostics where they are not required.

### Reload signature

A canonical reload signature includes gateway source ID, protocol whitelist, learning duration, and approved devices. It ignores dictionary order and pending-candidate-only updates, avoiding unnecessary platform reloads while candidates are collected.

Changes to the logical approval, protocol filter, or learning duration trigger reload. Current transient deduplication history is rebuilt after reload; selected runtime readings and diagnostics are preserved.

### Device removal

When a sender device is removed through Home Assistant's device registry, the integration:

1. resolves the sender's current gateway-scoped identifier;
2. removes its approval;
3. removes matching pending state;
4. clears cached payload state;
5. fires a sender-removal activity.

Gateway service devices are not removed through this sender-device path.

## Current boundaries and extension rules

- Home Assistant consumes `MS` pulse-pattern receptions and registered `MN` FIFO captures; `MU` and `MC` remain modelled but inactive.
- The generic engine covers the implemented pulse-pair and sync framing subset, not every descriptive RFFHEM field.
- Cross-gateway deduplication and automatic merging are intentionally absent.
- Gateway TX capability is represented in configuration, but no integration runtime transmit command is implemented yet.
- Payload/entity updates and entity selection are registry-driven. Units and Home Assistant device classes remain owned by the generic sensor entity for each supported entity kind.
- ESPHome and Python share serialized fixture expectations, but the same fixture file is not yet executed by a host-side C++ test runner.

When extending the integration, prefer this order:

1. add or update the declarative `ProtocolSpec`;
2. add the smallest necessary hook;
3. add positive, negative, and live-capture fixtures;
4. verify decoding and stable device identity independently;
5. route payload or events through existing generic paths;
6. document behavior and any current-schema impact;
7. update the backlog and affected technical documentation after validation when long-term scope changed.

## Related documents

- [DEVELOPMENT.md](DEVELOPMENT.md) — validation and contributor entry point.
- [BACKLOG.md](BACKLOG.md) — open long-term work and prioritization candidates.
- [MULTI_GATEWAY.md](MULTI_GATEWAY.md) — routing, isolation, frequency behavior, and future correlation.
- [FINAL_REVIEW.md](archive/FINAL_REVIEW.md) — archived release findings and acceptance evidence.
