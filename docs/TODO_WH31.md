# WH31 Protocol Import TODO

Reference implementation: Ralf9 `SIGNALduinoAdv_FHEM`, protocol 125 in
`FHEM/lib/signalduino_protocols.pm` and `FHEM/14_SD_WS.pm`.

## Protocol evidence

- [x] Preserve all three original Ralf9 `MN` captures:
  - `3024817F1CF565`
  - `3024F2394535F9`
  - `30248A272C78A9`
- [x] Verify and document family codes `0x30` and `0x37`.
- [x] Verify 868.35 MHz, 2-FSK, 17.25769 kBd, sync `0x2DD4`, and CC1101 FIFO reception.
- [x] Document the seven-byte WH31 payload and trailing FIFO padding.
- [x] Verify CRC-8 with polynomial `0x31` over bytes 0–4.
- [x] Verify Sum-8 over bytes 0–5 and compare it with byte 6.
- [ ] Confirm supported WH31E, WH31B, DP50, and DNT000005 variants from captures rather than by name alone.

## Decoder implementation

- [x] Extract the shared CRC-8 helper from protocol 204 into an internal Fine Offset helper.
- [x] Add `weather_wh31.py` with `WeatherWh31Reading`.
- [x] Decode sensor ID from byte 1.
- [x] Decode channel from bits 17–19 and add one.
- [x] Decode battery state from bit 20.
- [x] Decode temperature from bits 22–31 as `(raw - 400) / 10`.
- [x] Decode humidity from byte 4 and mark physically invalid values unavailable.
- [x] Keep protocol-specific CRC, checksum, family, and length validation in the WH31 decoder.

## Capture handling

- [x] Accept only `MN` captures for protocol 125.
- [x] Accept seven-byte protocol payloads and currently observed 20-byte FIFO captures with trailing padding.
- [x] Ignore trailing CC1101 FIFO padding after the seven WH31 bytes.
- [x] Reject malformed hex, wrong family, CRC failure, checksum failure, and too-short payloads.
- [x] Prove that WH31 family codes do not decode as protocol 204.
- [x] Add a stable identity hook from protocol, sensor ID, and channel, for example `P125#<id>:CH<n>`.
- [x] Exclude battery, temperature, humidity, and raw measurements from device identity.
- [x] Treat the same sensor ID on a different channel as a separate device.

## Registry integration

- [x] Register protocol `125` in `protocols.py`.
- [x] Use encoding `weather125`.
- [x] Add frequency `868.35 MHz` and recommended role `weather`.
- [x] Add the WH31 capture, payload, and identity hooks.
- [x] Set normalized payload length to 56 bits.
- [x] Keep status `experimental` and disable the protocol by default until live validation is complete.
- [x] Verify frequency priority and deterministic selection against protocol 204.

## Home Assistant entities

- [x] Add `weather125` to weather payload setup.
- [x] Create temperature, humidity, and battery entities.
- [x] Expose the WH31 channel in the device model and as a state attribute.
- [x] Reuse existing temperature, humidity, and battery translation keys.
- [x] Verify learning, approval, reload, initial payload restoration, removal, and unapproved behavior.

## Regression tests

- [x] Add positive decoding tests for all three original captures.
- [x] Assert sensor ID, channel, battery, temperature, humidity, encoding, and bits.
- [x] Add negative temperature and battery-low cases.
- [x] Add invalid CRC, invalid Sum-8, wrong family, malformed hex, wrong length, and wrong message-type tests.
- [x] Add padded 20-byte FIFO tests.
- [x] Add stable-identity tests with changed measurements and separate-identity tests for changed channels.
- [x] Add changed-sensor-ID tests that prove a different device is created.
- [x] Add protocol-204 overlap and non-match tests.
- [x] Add receiver routing, whitelist, learning, approval, payload dispatch, and entity lifecycle tests.
- [x] Add registry and protocol-matrix drift assertions.

## Validation and documentation

- [x] Run focused WH31 tests while iterating.
- [x] Run the complete Python test suite.
- [x] Run `git diff --check`.
- [x] Perform live capture validation with a real WH31 sender: the sender was detected and delivered plausible temperature, humidity, and battery data.
- [x] Document the payload layout, supported variants, original source, and known limitations in `PROTOCOLS.md`.
- [x] Mark protocol 125 implemented and tested in `PROTOCOL_MATRIX.md` after reference and regression validation.
- [ ] Update `ROADMAP.md` and move the WH31 milestone from deferred to completed only after acceptance.

## Acceptance criteria

- [x] All reference captures decode deterministically as protocol 125.
- [x] Invalid CRC, checksum, family, or length is rejected.
- [x] WH31 remains distinct from WH24/WH65 protocol 204.
- [x] Device identity stays stable when measurements change and separates devices with the same ID on different channels.
- [x] Approved WH31 devices expose the intended temperature, humidity, and battery entities.
- [x] The protocol remains disabled by default until a live capture has validated the complete path.
