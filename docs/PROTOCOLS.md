# Adding Protocols

This guide explains how to add or migrate a SIGNALduino/RFFHEM protocol without adding protocol-specific branches to the Home Assistant receive pipeline.

The registry in `protocols.py`, the `ProtocolSpec` model, and the generic engine in `protocol_engine.py` are the extension points. Simple pulse-pair protocols should require a definition, an identity hook, and tests. Add other hooks only when the protocol cannot be represented by the declarative fields.

See [PROTOCOL_MATRIX.md](PROTOCOL_MATRIX.md) for the complete Ralf9/RFFHEM inventory and the implemented, tested, and default-enabled status of every upstream definition.

## Current registration pipeline

The runtime uses this path:

```text
MS capture
  -> source_id routing and parser
  -> decoder_specs(frequency_hz)
  -> demodulate_protocol(spec, message)
  -> device_identity(spec, message, bits)
  -> DecodedFrame
  -> whitelist and learning/approval
  -> payload hook or event dispatch
```

`protocols.py` is the source of truth for:

- protocol names and IDs;
- default enablement;
- known frequencies;
- encoding labels;
- recommended Home Assistant roles;
- decoder priority;
- identity, filter, post-demodulation, and payload hooks.

## Supported declarative engine

The generic engine currently supports:

- `clockabs` or a clock resolved from `CP`;
- `clockpos` metadata in the protocol definition;
- `clock_tolerance`;
- two-element `zero`, `one`, and `sync` pulse pairs;
- frame splitting at detected sync pairs;
- repeated frames in one message;
- `length_min` and `length_max`;
- `padding_bits`;
- `reconstruct_bit`;
- optional `frame_filter`;
- optional `post_demodulation`;
- optional `capture_decoder`;
- optional `device_identity`;
- per-spec frame deduplication;
- overflow rejection through spec metadata.

For an automatic-clock protocol, `CP` or the shortest positive pulse selects the demodulation clock. For a numeric `clockabs` definition, Ralf9's absolute clock is used for pattern matching; a present `CP` is checked only against the configured tolerance. This fixed-clock behavior prevents measured sync or jitter patterns from shifting protocols such as FreeTec 32.1 into a broader overlapping definition.

Pulse factors are signed durations relative to the resolved clock. A negative value represents a low/space pulse and a positive value represents a high/mark pulse.

Other `ProtocolSpec` fields preserve RFFHEM information but are not yet interpreted by the generic engine. These include `start`, `start2`, `starti`, `pre_sync`, `end`, `pause`, `format`, `remove_zero`, `preamble`, `postamble`, and `modulematch`. Do not assume that setting one of these fields changes decoding. Extend the engine or add an explicit hook and test it.

## Minimal new protocol

### 1. Obtain a trusted capture and definition

Collect at least:

- one real positive `MS` or `MN` capture;
- at least one negative or near-miss capture;
- the expected raw bit string;
- the expected stable address and command;
- protocol ID and name;
- known frequencies;
- clock, zero/one patterns, and sync pattern;
- bit length range;
- recommended device role;
- default activation decision.

Treat source definitions as reference input, not automatic proof that the capture is interpreted correctly. Live captures and expected decoded fields are the primary regression contract.

### 2. Define the identity hook

A `device_identity` hook converts generic demodulated bits into `DecodedFrame`:

```python
def example_device_identity(spec, message, bits: str):
    from .models import DecodedFrame

    return DecodedFrame(
        protocol_id=spec.id,
        encoding="example",
        bits=bits,
        address=f"P{spec.id}#{bits[:16]}",
        command=bits[16:],
        display_address=None,
    )
```

The `address` must be stable across repeated measurements and button presses. Device identity must not contain mutable temperature, humidity, battery, trend, or command values. Put changing values in `command`, a payload object, or entity state instead.

The function may return a `DecodedFrame` for a valid frame or `None` for identity-level rejection. The generic engine skips anything that is not a `DecodedFrame`.

### 3. Add the registry entry

Place a `ProtocolSpec` in `PROTOCOL_REGISTRY` in `protocols.py` and import its hook:

```python
"123": ProtocolSpec(
    id="123",
    name="Example 123 sensor",
    comment="Reference description for the timing definition",
    encodings=("example",),
    known_freqs_hz=(433_920_000,),
    clockabs=300,
    clock_tolerance=0.30,
    zero=(1, -3),
    one=(3, -1),
    sync=(1, -31),
    length_min=24,
    length_max=24,
    development_status="experimental",
    enabled_by_default=False,
    decoder_priority=100,
    recommended_roles=("button",),
    device_identity=example_device_identity,
),
```

Choose a stable, unique `id`. It should not be inferred from a display address or encoding. Choose a unique encoding label unless multiple encodings from one protocol have a documented reason.

### 4. Add unit and regression tests

At minimum, add:

- a positive test that verifies protocol ID, bits, encoding, address, and command;
- a wrong clock test;
- a missing or incompatible sync test;
- too-short and too-long frame tests as applicable;
- a negative test for similar pulse timings belonging to another protocol;
- an identity test proving mutable fields are excluded from the address;
- a repeated-frame test if one burst can contain multiple frames;
- a protocol-registry test for priority, known frequency, name, roles, and default state when relevant.

A compact positive engine test has this shape:

```python
def test_demodulates_example_protocol(self) -> None:
    message = (
        "MS;P0=300;P1=-9300;P2=900;P3=-300;"
        "D=01" + "23" * 24 + ";CP=0;SP=1;"
    )

    frames = decode_protocol_frames(PROTOCOL_REGISTRY["123"], message)

    self.assertEqual(len(frames), 1)
    self.assertEqual(frames[0].protocol_id, "123")
    self.assertEqual(frames[0].bits, "1" * 24)
    self.assertEqual(frames[0].address, "P123#...expected...")
```

Prefer exact live fixtures over approximated timings. If a capture includes dynamic fields, store the original capture and assert both the decoded bits and stable identity explicitly.

## ProtocolSpec reference

### Identity and UI

| Field | Meaning |
| --- | --- |
| `id` | Stable registry and RFFHEM protocol identifier. |
| `name` | Human-readable protocol label. |
| `comment` | Optional definition/source context. |
| `encodings` | Encoding labels emitted by identity hooks and used for role/UI mappings. |
| `known_freqs_hz` | Frequencies on which the protocol can be selected and decoded. |
| `recommended_roles` | Roles offered when approving a sender. |
| `development_status` | Status label such as `experimental`, `stable`, or `fallback`. |
| `enabled_by_default` | Controls membership in `DEFAULT_PROTOCOL_IDS`. |
| `decoder_priority` | Lower values win earlier; use explicit gaps between protocols. |
| `exclusive` | Used by `resolve_registered` to select one exclusive protocol or combine non-exclusive matches. |

The normal receiver iterates `decoder_specs` and stops at the first protocol producing decoded frames. `resolve_registered` exposes ambiguity information, but the active runtime receiver does not currently use its `protocol_ids` result for UI or diagnostics.

### Timing and framing

| Field | Meaning |
| --- | --- |
| `clockabs` | Expected absolute clock in microseconds when available. |
| `clockpos` | RFFHEM clock-position metadata. Descriptive in the current engine. |
| `clock_tolerance` | Relative tolerance used against pulse factor * clock. |
| `one` | Two signed pulse factors for a one bit. |
| `zero` | Two signed pulse factors for a zero bit. |
| `float_pattern` | Optional tristate/floating definition; not interpreted automatically. |
| `sync` | Two signed pulse factors identifying a frame boundary. |
| `length_min` / `length_max` | Accepted bit count after post-processing, padding, and reconstruction. |
| `padding_bits` | Bits removed from the beginning after demodulation. |
| `reconstruct_bit` | `0` or `1` appended after demodulation. |

If both `CP` and numeric `clockabs` exist, `CP` is checked against the configured tolerance but `clockabs` remains the demodulation clock. This matches Ralf9's numeric fixed-clock definitions. Automatic-clock protocols use the referenced `CP`, falling back to the shortest positive pattern when necessary.

### Hooks

`capture_decoder(spec, message)` handles formats whose bytes are already synchronized by hardware, such as CC1101 FIFO packets. It returns one or more bit strings into the common length, identity, and payload pipeline and can consume `MN` as well as `MS`.

`frame_filter(spec, message)` runs before pattern or capture decoding. Use it for a protocol-specific precondition that is not represented by normal timing metadata. Return false to reject the message.

```python
def example_filter(spec, message) -> bool:
    return not message.overflow
```

For common overflow behavior, prefer `metadata={"reject_overflow": True}` over a one-off filter.

`post_demodulation(spec, message, bits)` runs after pair decoding and before padding, reconstruction, and bit-length validation. Return a string of bits, or a falsey value to discard the frame.

```python
def example_post_demodulation(spec, message, bits: str) -> str:
    return bits[::-1]
```

`device_identity(spec, message, bits)` runs after generic demodulation. It is required for runtime decoding because `decode_protocol_frames` only returns frames with an identity hook.

`payload_decoder(bits)` receives the raw bit string after entity approval/dispatch and returns the protocol's payload object. For a weather-like protocol, register it separately from identity:

```python
def decode_example_payload(bits: str):
    return ExampleReading(
        sensor_id=int(bits[:8], 2),
        temperature=int(bits[8:20], 2) / 10,
    )
```

Registering a payload decoder changes dispatch behavior: approved frames go through the payload path and do not create non-payload sender event entities.

    Payload protocols also declare `payload_entities` in the registry. Each description maps an entity kind to a payload field and can mark it optional. A protocol-specific `payload_metadata` hook supplies model attributes and device-model suffixes without making the entity module import individual reading classes.

## Stable identity rules

A sender's persisted identity is based on its encoding and address, then scoped by gateway:

```text
<encoding>_<address>
sender:<source_id>:<device_key>
```

To remain stable:

- use a sender ID or fixed address bits only;
- exclude measurements, battery flags, channel modes, and trends unless the protocol definition proves they are immutable identity;
- exclude button/command values for multi-button remotes;
- normalize the representation once in the identity hook;
- do not use display formatting or translated names as storage identity;
- make the address stable and unambiguous for current formatting, lookup, and diagnostics helpers if a special prefix is needed.

For protocols with one stable address and changing commands, emit the changing portion as `command`. For measurement protocols, preserve the full bits for payload interpretation but use only the sensor identifier as address.

## Default activation and development status

Keep new protocols experimental and disabled by default until positive captures, negative tests, and a documented Home Assistant path exist.

Default-enabled protocols affect every new config entry. Review false-positive overlap before enabling one by default, especially when another protocol shares clock or pulse patterns.

Protocol 0 is the intentional exception and remains an opt-in generic fallback. Do not silently replace a stable declarative protocol with Protocol 0 when a capture fails.

## Frequency and priority

`known_freqs_hz` is an inclusion boundary for decoder selection and the options UI. A protocol is offered and tried only when the configured gateway frequency is present in this tuple. Use an empty tuple only for definitions that must not become selectable on a configured gateway.

Priority values are compared after frequency matching. Use lower values for better established or more specific definitions and leave gaps for future protocols. Protocols that overlap must have an explicit, tested precedence.

## Payload, role, and entity considerations

Set `recommended_roles` from existing roles in `DEVICE_ROLES`:

```text
bell
button
remote
weather
```

A protocol with multiple encodings should map all expected encodings in `encodings`; otherwise role lookup falls back to Protocol 0 behavior. A payload protocol currently also needs matching sensor entity setup in `sensor.py`/`entities/weather.py`; adding a payload hook alone does not automatically create arbitrary entity classes.

When a decoder supplies a new event role, implement and register the entity behavior explicitly, then verify initial setup, live updates, device info, area application, and removal.

## Translation considerations

English protocol names live in `PROTOCOL_REGISTRY`. The current protocol UI also has explicit German display mappings in `protocols.py`. Update localized mappings and translation-related tests when adding a user-visible protocol label or entity role.

## Protocol 125 / Fine Offset WH31 and DP50

Protocol 125 follows Ralf9's `SIGNALduinoAdv_FHEM` definition and `14_SD_WS.pm` decoder. It uses 868.35 MHz 2-FSK at approximately 17.25769 kBd, sync `0x2DD4`, and the CC1101 FIFO path. The normalized Home Assistant payload is the first seven bytes of the `MN` data; the current 20-byte ESPHome packet buffer may append padding, which the capture hook ignores.

The accepted family bytes are `0x30` and `0x37`. The payload layout is:

- byte 0: family code;
- byte 1: stable sensor ID;
- bits 17–19: channel, encoded as zero to seven and exposed as one to eight;
- bit 20: battery, where zero is OK and one is low;
- bits 22–31: offset-encoded temperature, decoded as `(raw - 400) / 10`;
- byte 4: relative humidity;
- byte 5: CRC-8 with polynomial `0x31` over bytes 0–4;
- byte 6: Sum-8 over bytes 0–5.

Malformed hex, unsupported families, invalid CRC or Sum-8, invalid lengths, and non-`MN` messages are rejected. Humidity above 100 percent is unavailable. Stable device identity is `P125#<sensor-id>:CH<channel>`. The channel is part of identity to avoid merging distinct physical sensors that reuse the same sensor ID; battery and measurements remain excluded. The channel is also shown in the Home Assistant device model and as an attribute on the temperature, humidity, and battery entities.

The implementation supports the behavior demonstrated by the three preserved Ralf9 captures and a real WH31 sender tested successfully on two channels with plausible values. Protocol 125 is stable and enabled by default. The related Home Assistant entities are temperature, humidity, and battery; the tested channels remain separate sender devices.

## Protocol 205 / Fine Offset WH25, WH25A, and WH32B

Protocol 205 follows Ralf9's 868 MHz 2-FSK FIFO definitions and `SD_WS_205` payload decoder. The current Home Assistant implementation keeps one registry ID, `205`, and recognizes both source variants:

- protocol 205: seven-byte payload without mandatory XOR bitsum;
- protocol 205.1: eight-byte payload with a required reversed-nibble XOR bitsum.

The first hexadecimal nibble is `E`. The FHEM source lays out the remainder as sensor ID, battery and high temperature bits, low temperature byte, humidity, pressure, Sum-8, and optionally the reversed-nibble XOR result. Sum-8 covers bytes 0–5 and is stored in byte 6. For the eight-byte variant, XOR over bytes 0–5 is nibble-reversed and stored in byte 7.

Temperature is decoded as `((high-bits & 3) * 256 + low-byte - 400) / 10`, humidity is a byte value, pressure is a two-byte value divided by 10, and bit 12 maps `1` to battery OK and `0` to low battery. Stable identity is `P205#<sensor-id>`; mutable weather measurements and battery state are excluded.

The capture hook accepts synchronized `MN` packets. A valid nonzero eighth byte is treated as the WH25A bitsum and must validate; zero is treated as the padded seven-byte protocol-205 form. Protocol 205 is stable and enabled by default after real `SD_WS_205` capture validation confirmed the field positions, pressure range, and seven-byte classification.

The current live seven-byte sensor carries bit 12 = `0`, which the Ralf9/FHEM mapping interprets as low battery. The current mapping is intentionally preserved. A same-capture FHEM comparison is no longer available, so any future change requires another independent reference. The available hardware emits only the seven-byte variant; a live eight-byte WH25A capture still requires a different physical sensor.

## Protocol 204 / Fine Offset WH65B

Protocol 204 reproduces the RFFHEM `SD_WS_204` FSK path. It is hardware-validated, enabled for new config entries by default, and prioritized for 868.35 MHz gateways.

The original radio definition uses 2-FSK at approximately 868.3/868.35 MHz, 17,257.69 baud, sync `0x2DD4`, and CC1101 FIFO mode (`B20`) rather than pulse-pair `MS` reception. Home Assistant receives `MN;D=<hex>` after hardware sync. The capture decoder accepts the 16-byte base payload plus an optional 17th sum byte and ignores trailing FIFO padding.

Byte 0 must be `0x24`, byte 1 is the sensor ID, and byte 15 is CRC-8 with polynomial `0x31` over bytes 0–14. The optional sum byte is tolerated like the source RFFHEM implementation.

For `WH24_65B`, the payload supplies temperature, humidity, battery, wind direction, average wind, gust, rain counter, UV index, and light. FHEM scaling is preserved: wind × 0.06375 m/s, gust × 0.51 m/s, and rain × 0.254 mm. Stable identity is `P204#<sensor-id>` and excludes measurements.

Approved devices receive temperature, humidity, battery, wind direction, wind speed, gust, rainfall, UV index, and illuminance sensors. Invalid family, length, or CRC values are rejected; sentinel values become unavailable. Humidity above 100 percent and wind directions above 359 degrees are also unavailable. A real 20-byte gateway capture has validated the packet/FIFO path, while the decoder intentionally normalizes only the first 16 or 17 protocol bytes and ignores the remaining FIFO bytes.

## Weather 0.1 RFFHEM behavior

Weather 0.1 uses automatic clock resolution from `CP`, zero `(1, -6)`, one `(1, -12)`, sync `(1, -26)`, and 24–32 raw data bits. Its RFFHEM payload adapter right-pads demodulated bits to a byte boundary and conceptually appends the CUL `00` postamble. The generic decoder continues to expose the unpadded bits in `DecodedFrame.bits`.

Unknown 24-bit frames follow ABS700. Longer frames first attempt Mebus with the source CRC `sum(nibbles[1:7]) - 1`, then fall back to AURIOL if Mebus is invalid. A separate explicit TCM97 decoder preserves the source 24-bit branch for future model selection. Protocol 0.1 does not provide humidity in these branches.

Canonical identity includes model and source ID, for example `P0.1#Mebus:9B`. Changing measurements, channel, battery, mode, and trend do not alter the identity. The old `P0.1#<bits>` format is not normalized automatically.

## Complete protocol addition checklist

1. Save the original `MS` or `MN` capture in a fixture or dedicated test.
2. Document protocol ID, source definition, clock, patterns, sync, lengths, and frequency.
3. Add the identity hook in a focused protocol module or existing compatible module.
4. Add the `ProtocolSpec` to `PROTOCOL_REGISTRY`.
5. Add payload or filter hooks only if required.
6. Verify generic demodulation without adding branches to `event.py` or the receiver.
7. Assert bits, address, command, and payload separately.
8. Add negative clock, pattern, sync, length, overflow, and ambiguity tests.
9. Check whitelist UI, default enablement, role mapping, and localized name.
10. Test learning, approval, live dispatch, restart/reload, and device removal when the new protocol reaches Home Assistant integration.
11. Run the complete Python suite.
12. Run ESPHome config/build validation when the change touches the message contract.
13. Update this file and [ARCHITECTURE.md](ARCHITECTURE.md); add only genuinely long-term follow-up work to [BACKLOG.md](BACKLOG.md).
