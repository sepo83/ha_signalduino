# Roadmap

This document tracks the current release state and deferred work. Historical review evidence remains in [`archive/FINAL_REVIEW.md`](archive/FINAL_REVIEW.md).

## Current position

The integration currently provides:

- version-4 gateway configuration and strict current-schema persistence;
- typed `MS`, `MU`, `MC`, and byte-aligned `MN` messages;
- a registry-backed protocol engine and stable sender identities;
- receiver routing, learning, approval, diagnostics, and per-gateway deduplication;
- event and weather entities with gateway-scoped Home Assistant devices;
- separate 433.92 MHz ASK/OOK and 868.35 MHz 2-FSK ESPHome examples;
- Weather 0.1 RFFHEM framing and Fine Offset WH24/WH65 protocol 204;
- Fine Offset WH31/DP50 protocol 125 with two-channel live hardware validation;
- stable Fine Offset WH25/WH25A/WH32B protocol 205 with live capture validation;
- complete SIGNALduino/RFFHEM protocol support inventory with registry drift checks.

The current validation baseline is **186 passing Python tests**. Both ESPHome examples pass configuration validation, and the 868.35 MHz firmware has passed a full compile including the `MN` debug formatter.

## Completed milestones

| Milestone | Status | Result |
| --- | --- | --- |
| Core architecture and Home Assistant adaptation | Done | Registry/engine, protocol-neutral reception, learning, approval, entities, diagnostics, persistence, and reload/removal coverage. |
| Multi-gateway and frequency isolation | Done | Independent source IDs, frequencies, runtime state, and sender device identifiers. |
| Weather 0.1 RFFHEM takeover | Done | Reference timing, CUL framing, model branches, Mebus CRC, model-aware identity, and relearning documentation. |
| Fine Offset WH24 / WH65 protocol 204 | Done | Hardware-validated 868.35 MHz `MN` reception, CRC payload decoding, nine weather entities, stable identity, and default enablement. |
| Fine Offset WH31 / DP50 protocol 125 | Done | Ralf9-compatible 868.35 MHz `MN` reception, CRC/Sum-8 validation, channel-aware identity, live two-channel verification, weather entities, and default enablement. |
| SIGNALduino protocol support matrix | Done | Ralf9/RFFHEM upstream inventory, local implementation/test/default status, explicit ID deviations, and registry-to-documentation drift coverage. |

## Fresh-install persistence boundary

The integration accepts config-entry version 4 and complete schema-version-4 options. Complete 0.3.x and 0.4.x entries are migrated selectively so exact former default whitelists gain newly default-enabled protocols while customized whitelists remain unchanged. Older or incomplete versions, legacy keys, and unscoped registry identifiers are rejected rather than normalized. Unsupported installations must recreate the config entry and relearn/approve senders.

## Explicitly deferred work

These items are not part of the current completed feature set unless separately scheduled and accepted.

### Review ITv1 and FreeTec 32.1 overlap

Resolved. Ralf9 defines ITv1 with automatic clock selection and FreeTec 32.1 with an absolute 150 µs clock. The generic engine incorrectly substituted a captured `CP` value for fixed-clock protocols, causing the `P32#371BA3` burst to fall into ITv1 even though FHEM classified both physical buttons as protocol 32. Fixed-clock protocols now use `clockabs` for matching after validating observed `CP` tolerance, while FreeTec receives deterministic precedence over the broader ITv1 timing definition. The live captures `P32#371BA3` and `P32#B6B3A3` are regression-covered as protocol 32.1 and both retain stable FHEM-equivalent addresses.

### Fine Offset WH25 / WH25A / WH32B protocol 205

Protocol 205 is implemented from the Ralf9 `SD_WS_205` source path and is stable and enabled by default. The registry, seven/eight-byte capture handling, Sum-8, optional reversed-nibble bitsum, stable ID-only identity, pressure payload field, and temperature/humidity/pressure/battery entities are covered by source-layout and live-capture regressions.

Before marking this complete:

- compare the captured battery bit with FHEM output and determine whether the
  live sensor reports a real low-battery condition or a firmware-specific
  polarity exception;
- preserve the current Ralf9 mapping until that comparison is conclusive.

Current implementation evidence and the remaining battery comparison are tracked in [TODO_WS205.md](TODO_WS205.md).

### Unify project and integration naming

Adopt **HA SignalDuino** as the user-facing and documentation name of this Home Assistant integration. Keep the technical domain, Python package, repository identifiers, config-entry data, and device identifiers on `ha_signalduino` so existing installations and persisted identities remain compatible. Reserve **SIGNALduino** for references to the original firmware, Ralf9/RFFHEM implementation, and upstream protocol behavior. Internal Python classes should continue using `SignalDuino...`.

Before implementing or marking this complete:

- inventory every visible `Signalduino`, `SignalDuino`, `SIGNALduino`, `SIGNALDuino`, and `ha_signalduino` occurrence;
- classify each occurrence as user-facing branding, technical identifier, internal Python symbol, or upstream attribution;
- change the manifest integration name, config-flow titles, options-flow titles, README headings, changelog wording, device/model text, notifications, diagnostics labels, and log messages where they refer to this integration to **HA SignalDuino**;
- preserve `ha_signalduino` for the Home Assistant domain, `manifest.json` domain, imports, event namespaces, diagnostics provider IDs, translations file location, package paths, config-entry identity, unique IDs, and device identifiers;
- preserve **SIGNALduino** when naming the upstream firmware, FHEM module, Ralf9/RFFHEM sources, protocol definitions, or serialized message terminology;
- keep Python class and model names in `SignalDuino...` form instead of introducing `HaSignalduino...` aliases;
- update English and German strings together and adjust translation tests for titles and integration labels;
- update README, development, architecture, testing, protocol, and release documentation where `ha_signalduino` is used as a display name rather than a technical identifier;
- add a naming regression test for the manifest and primary English/German config-flow strings;
- add assertions that existing domain, package path, event type, unique-ID, and device-identifier formats are unchanged;
- document the compatibility boundary explicitly so users and contributors do not rename the domain or migrate existing config entries as part of this work;
- run translation tests, the complete Python suite, and `git diff --check`;
- review the final user interface and documentation for mixed branding before acceptance.

Acceptance requires one visible name, **HA SignalDuino**, while technical and persisted `ha_signalduino` identifiers and upstream **SIGNALduino** attribution remain intact and explicitly documented.

### Signal-strength placement review

Review whether RF reception strength belongs on the gateway service device, on individual sender/sensor devices, or on both. The current gateway-level RF-quality entity is a structural reception estimate, not authenticated sender RSSI, so moving or duplicating it must not imply per-sender radio measurements that the event contract cannot provide.

Before implementing a change:

- identify which reception formats provide reliable strength or RSSI metadata;
- verify whether values are per packet, per gateway, or associated with a trusted approved sender;
- define behavior for stale values and unknown or mixed-strength transmissions;
- decide the Home Assistant device/entity ownership and naming;
- update diagnostics, translations, entity lifecycle, and privacy/redaction tests;
- validate that gateway activity remains available when no sender is identified.

### Link ESPHome and gateway devices in Home Assistant

Evaluate whether the ESPHome device represented by the native API can be linked to the integration's gateway service device in Home Assistant.

The discovery/identity design must consider:

- available ESPHome device identifiers and whether they can be added without requiring extra user input;
- `via_device` or connection/identifier conventions supported by the current Home Assistant device registry API;
- one-to-one gateway linking without merging distinct gateways or sender devices;
- missing, renamed, migrated, or offline ESPHome devices and safe setup behavior in each case;
- config-flow discovery versus explicit `source_id` configuration;
- regression tests for link creation, reload, removal, and unlinked fallback behavior.

### Shared C++ fixture runner

The shared JSON fixtures are consumed by Python tests, but there is no host-side C++ executable that executes the same file against the formatter. This is a testing improvement, not a current parser or runtime feature.

Before implementing it:

- define a portable C++ test target;
- expose or adapt formatter helpers for host execution;
- avoid coupling the runner to a full ESPHome build;
- compare exact serialized output with the shared fixture contract;
- integrate invocation into development and CI instructions.

### Cross-gateway deduplication

Per-gateway deduplication is complete. Automatic correlation across two source IDs is deliberately disabled.

A future opt-in design must preserve independent gateway diagnostics and device identities, use bounded monotonic timing, include protocol and payload-aware fingerprints, and keep ambiguous or unauthenticated matches separate. See [MULTI_GATEWAY.md](MULTI_GATEWAY.md).

### Transmission support

ESPHome exposes a radio transmitter, and gateway capabilities persist `gateway_can_transmit`, but Home Assistant has no protocol encoder or transmit command path yet.

A future TX milestone requires:

- protocol-specific encoding rather than generic device toggles;
- an authenticated Home Assistant service path;
- gateway capability checks and routing by `source_id`;
- tests for round trips or known serialized pulses;
- explicit handling of RX/TX radio switching and failures.

### Additional message formats

`MU` and `MC` are typed and parsed, but the active receiver accepts `MS` and `MN`. Enabling `MU` or `MC` requires concrete wire semantics, protocol/engine support, fixtures, and error/dispatch tests.

### Arbitrary protocol entity generation

Payload interpretation is registry-driven, but Home Assistant entity setup is still explicit for current supported sensor categories. A future generic entity system needs a stable protocol payload schema, units, device classes, state classes, and migration strategy; it must not infer entity types from arbitrary decoder objects.

### Single-source gateway frequency

ESPHome examples currently require both `signalduino_frequency` (for example `433.92MHz`) for CC1101 configuration and `signalduino_frequency_hz` (for example `433920000`) for Home Assistant event metadata. This avoids relying on ESPHome substitution arithmetic, but duplicates the frequency and permits mismatched example values.

A future improvement should accept one canonical frequency value and derive both the ESPHome radio value and numeric Hertz metadata from it. Before implementing this:

- verify which unit formats the CC1101 component accepts in YAML and substitutions;
- prefer numeric Hertz or one documented canonical representation;
- validate 433.92 MHz and 868.35 MHz examples against `esphome config`;
- add checks proving the radio configuration and emitted `gateway_frequency_hz` remain identical;
- retain an explicit schema/error path for unsupported frequencies.

### Gateway discovery from ESPHome events

A future discovery flow can detect ESPHome gateways that are not yet represented by a config entry. The integration would listen globally for `esphome.signalduino_ms`, identify an unknown `source_id`, and use event metadata such as `gateway_frequency_hz` to prefill a Home Assistant config flow.

Discovery should be user-confirmed rather than automatically creating entries because the RF event proves only that an event with a given source ID was received, not that the sender identity is authenticated. At least one received RF message is required; a silent gateway cannot be discovered from the current event-only contract.

Before implementing this:

- add a global listener that runs outside per-entry `source_id` routing;
- ignore events belonging to existing entries and deduplicate repeated discovery notifications;
- prefill `source_id`, frequency, and receive/transmit capability metadata when available;
- require explicit user confirmation before creating the config entry;
- extend ESPHome event metadata with `gateway_can_receive`, `gateway_can_transmit`, and optionally component/firmware version;
- define behavior for changed frequency or capabilities on a later event;
- add discovery, duplicate-notification, ignore, confirmation, and multi-gateway lifecycle tests.

## Quality targets for future work

All new milestones should preserve these rules:

- one config entry per gateway;
- `source_id` before payload parsing as the primary routing boundary;
- no protocol-specific receive branches in `event.py`;
- stable device identity excludes mutable values;
- protocol 0 remains opt-in;
- unknown senders are collected only during active learning;
- user approval remains necessary before entity creation;
- RF payloads are not treated as authenticated identity;
- every behavior change has positive and negative regression coverage;
- every schema or identity change updates the current-schema validator and tests; legacy persistence conversion is not implied;
- sensitive raw bits, addresses, commands, and gateway identifiers remain redacted from diagnostics as required.

## Status update rule

When a milestone changes:

1. update the corresponding milestone or deferred item;
2. update the relevant architecture, protocol, ESPHome, multi-gateway, or testing document;
3. run the complete Python suite and applicable ESPHome validation;
4. record release findings and final acceptance in a review record under `docs/archive/`;
5. do not mark work complete based only on code presence; verify acceptance criteria and known limitations.
