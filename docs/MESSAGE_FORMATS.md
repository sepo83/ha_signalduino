# Message Formats

This document describes the SIGNALduino serial messages represented by the Python integration and emitted by the ESPHome formatter. It distinguishes the serialized wire format from the Home Assistant event envelope.

## Scope

The message parser supports the prefixes:

- `MS`: synchronized pulse pattern data;
- `MU`: unsynchronized pulse pattern data;
- `MC`: Manchester-encoded data;
- `MN`: byte-aligned CC1101 FIFO data.

All four are represented by `MessageType` and can be parsed into `SignalDuinoMessage`. The active reception pipeline accepts `MS` and registered `MN` capture decoders. `MU` and `MC` remain parser-only.

## Home Assistant event envelope

ESPHome sends the native event `esphome.signalduino_ms` with these fields:

```yaml
source_id: rf-gateway-433
message_type: MS
message: "MS;P0=300;P1=-9300;D=...;CP=0;SP=1;"
gateway_frequency_hz: 433920000
signalduino_contract_version: 1
```

Field rules:

| Field | Type | Purpose |
| --- | --- | --- |
| `source_id` | string | Primary gateway routing key. Must match one configured config entry. |
| `message_type` | string | Declared serial prefix. If present, it must equal the prefix in `message`. |
| `message` | string | Raw `MS`, `MU`, or `MC` payload. |
| `gateway_frequency_hz` | positive integer | Reported radio frequency used for decoder filtering and diagnosis. |
| `signalduino_contract_version` | positive integer | Major version of the HA SignalDuino ESPHome event contract. |

`source_id` and frequency are optional to the generic parser, but the checked-in ESPHome configuration emits both. An empty `source_id`, boolean/invalid frequency, zero/negative frequency, inconsistent `message_type`, or malformed raw message raises a typed gateway or message error in strict parsing mode.

The contract version is optional so ESPHome nodes flashed before contract versioning continue to work as `legacy_compatible`. The current HA integration supports contract major version 1. A newer, explicitly reported major version is rejected before protocol decoding and shown as `contract_incompatible`; it is never treated as a malformed RF frame.

The tolerant event parser returns `None` for the same invalid inputs.

## Common serialization rules

A serial message:

- starts with one of `MS`, `MU`, `MC`, or `MN`;
- separates fields with semicolons;
- permits a trailing semicolon;
- accepts the known numeric and flag fields below;
- ignores unknown fields while preserving the original `raw` text;
- parses known repeated fields according to their last occurrence.

Whitespace is not stripped from fields. Field names and prefix values are case-sensitive.

Unknown fields are not currently exposed as structured metadata. Consumers that need an unknown extension must extend the parser and typed model explicitly rather than reparsing the raw message in a decoder.

## `MS` format

`MS` represents pulse durations grouped into patterns plus a sequence of references to those patterns. It is the current ESPHome-to-Home-Assistant wire format.

```text
MS;P0=<duration>;P1=<duration>;...;D=<pattern-sequence>;CP=<clock-index>;SP=<sync-index>;CV=<component-version>;R=<rssi>;O;
```

Example:

```text
MS;P0=300;P1=-9300;P2=900;P3=-300;D=012323232323;CP=0;SP=1;CV=1;
```

### Pattern fields: `P0` through `PF`

Each field has the form `Pn=<duration>`:

- `n` is one hexadecimal digit from `0` to `F`;
- the stored pattern index is an integer from 0 to 15;
- duration is a signed decimal integer in microseconds;
- a positive value represents a high/mark pulse;
- a negative value represents a low/space pulse;
- zero is syntactically valid, but is not emitted by the current ESPHome formatter.

The C++ formatter uses at most eight patterns (`P0` through `P7`). The Python parser accepts the wider hexadecimal pattern range so it remains compatible with SIGNALduino-style messages.

Patterns are not bits by themselves. They are reusable pulse-duration symbols.

### Data field: `D`

`D` is a sequence of hexadecimal references to entries in the pattern table. It commonly contains repeated pairs that encode zero, one, floating, start, or sync elements after a protocol definition is applied.

`D` is allowed to be absent or empty by the generic parser. Protocol decoders and the active reception pipeline may reject messages whose sequence cannot satisfy their framing and length requirements.

The parser does not validate every `D` character against the available patterns. Protocol engines perform the semantic checks needed for decoding.

### Clock pattern: `CP`

`CP` is a hexadecimal pattern index:

```text
CP=0
CP=A
```

It identifies the pattern used as the clock reference. A protocol may instead provide an absolute clock in its specification, but a `CP` value that points to a missing pattern is not accepted by the generic engine.

### Sync pattern: `SP`

`SP` identifies the hexadecimal sync pattern index:

```text
SP=1
SP=-1
```

`-1` is a valid special value indicating that no usable sync pattern was detected. Known protocols typically require a concrete sync; the optional generic Protocol 0 path may still use a structurally acceptable unsynchronized message as a heuristic candidate.

### Overflow flag: `O`

A standalone `O` means that the ESPHome capture exceeded its serialization limit. The current formatter retains the first 254 pulses and then adds `O`.

Overflow does not automatically invalidate a message. A registered protocol may accept a complete frame before the retained boundary or reject overflow through a frame filter.

### RSSI: `R`

`R` is a decimal integer. When present, it is stored in `SignalDuinoMessage.rssi` and retained in the raw representation.

The current fixture uses decimal values and the C++ examples do not currently emit RSSI. Reception deduplication intentionally excludes RSSI, so changes in the transient signal level do not produce a different structural reception key.

### Component version: `CV`

`CV` is the major version of the `signalduino_ms` C++ serializer. Current firmware includes `CV=1` directly in generated `MS` messages so Home Assistant can identify the actually compiled formatter, independently of the YAML envelope contract. Older C++ firmware without `CV` remains accepted as legacy-compatible. A future unsupported reported version is rejected before protocol decoding.

### Current ESPHome `MS` limits

The checked-in formatter:

- requires at least 40 original pulses;
- ignores pulses shorter than 90 µs in absolute duration;
- groups equal-sign durations within a 20% threshold;
- limits grouped patterns to eight;
- limits serialized pulse references to 254;
- searches for a frequent positive clock pattern;
- emits a message when a clock exists even if sync detection returns `-1`.

These limits belong to the ESPHome formatter. The protocol registry owns per-protocol clock tolerances and framing rules.

## `MN` format

`MN` carries a CC1101 FIFO packet already synchronized and aligned by hardware:

```text
MN;D=245067E287410000000100020000008C14000000;R=71;
```

`D` is a hexadecimal byte string. A registered `capture_decoder` decides which payload bytes are relevant. The 868.35 MHz example emits the RFFHEM `B20` packet width of 20 bytes. Protocol 204 normalizes the first 16 or 17 bytes and ignores trailing padding after family and CRC validation.

## `MU` format

`MU` represents unsynchronized pulse-pattern data. The generic field parser uses the same known `P`, `D`, `CP`, `R`, and `O` rules as `MS`:

```text
MU;P0=400;P1=-1200;D=010101;CP=0;R=20;
```

The type distinction is preserved, but the current decoder engine and Home Assistant receiver do not decode `MU`. Runtime receipt currently raises `UnsupportedMessageTypeError` rather than treating it as `MS`.

## `MC` format

`MC` represents a Manchester message. A representative parser-level shape is:

```text
MC;LL=-400;LH=400;D=01;C=1234;L=20;
```

The parser currently recognizes the `MC` prefix and preserves the complete raw text, but it does not model dedicated Manchester fields such as `LL`, `LH`, `C`, or `L` as typed values. They remain part of `raw` until a concrete format and decoder contract is defined.

The active receiver does not decode `MC`. Add typed fields, fixtures, engine semantics, and positive/negative tests before enabling this format for runtime reception.

## Parsed Python model

`SignalDuinoMessage` contains:

```text
message_type
raw
source_id
gateway_frequency_hz
contract_version
patterns
data
clock_pattern
sync_pattern
overflow
rssi
component_version
```

The serial parser fills the protocol-neutral fields and `component_version`. The event parser then attaches `source_id`, `gateway_frequency_hz`, and `contract_version`.

`patterns` is a mapping from hexadecimal index to signed duration. Unknown raw fields are retained only in `raw`.

## Reception and error behavior

Strict raw parsing raises `MessageParseError` with code `invalid_message` for:

- non-string messages;
- unknown prefixes;
- invalid numeric `P`, `CP`, `SP`, or `R` fields.

Strict event parsing can additionally raise `GatewayMetadataError` with code `invalid_gateway_metadata` for invalid event envelopes or gateway metadata.

Valid `MU` or `MC` input is a format-level parse success but causes `UnsupportedMessageTypeError` in the current reception pipeline (`unsupported_message_type`).

A valid `MS` that no registered decoder accepts is diagnosed as `decode_failed` with reason `unsupported_frame`; it is not treated as a parser error.

## Compatibility fixtures

Shared serialized examples live in `tests/fixtures/signalduino_messages.json`. Current fixtures cover:

- an ITv1-style repeated sync frame;
- a stable clock with `SP=-1`;
- overflow;
- RSSI;
- an unknown field.

The fixture `version` mirrors `SIGNALDUINO_CONTRACT_VERSION`, and every `MS` fixture includes a `CV` value matching `SIGNALDUINO_MS_COMPONENT_VERSION`; both links are guarded by regression tests. The Python suite verifies the expected pattern map, data, clock/sync indices, overflow, RSSI, and component version. When changing the ESPHome serializer or parser, update fixtures and both sides of the contract together.

## Extension checklist

When adding or changing a message type or field:

1. define the field syntax and whether it is mandatory or optional;
2. add the typed model property;
3. update strict and tolerant parsing behavior;
4. add valid and invalid serialized fixtures;
5. add event-envelope metadata tests if the field belongs to ESPHome events;
6. implement decoder semantics before allowing runtime reception;
7. update shared Python/C++ fixtures or C++ tests where applicable;
8. document compatibility, contract changes, and any required current-schema update here.
