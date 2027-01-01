# SD_WS_205 / WH25 Protocol Import TODO

Reference implementation: Ralf9 `SIGNALduinoAdv_FHEM`, protocol 205 in
`FHEM/lib/signalduino_protocols.pm`, `FHEM/00_SIGNALduinoAdv.pm`, and
`FHEM/14_SD_WS.pm`.

## Scope and compatibility

- [x] Treat FHEM model `SD_WS_205` as protocol 205 and not as WH31 protocol 125.
- [x] Support the Ralf9 variants identified as WH25, WH25A, and WH32B.
- [x] Distinguish protocol `205` (without mandatory bitsum/XOR) from `205.1`
  (WH25A firmware with required bitsum/XOR).
- [x] Decide whether the Home Assistant registry uses one protocol 205 with a
  payload variant flag or two explicit registry IDs.
- [x] Keep the protocol disabled by default until real captures, overlap tests,
  identity tests, and Home Assistant lifecycle validation are complete.

## Capture evidence

- [x] Obtain at least one raw `MN` capture from the user's `wk_wetter` /
  `SD_WS_205` sensor.
- [x] Preserve at least three valid captures covering changing temperature,
  humidity, pressure, battery state, and repeated transmissions.
- [ ] Preserve captures from both relevant variants:
  - seven-byte WH25/WH32B payload without mandatory bitsum;
  - eight-byte WH25A payload with reversed-nibble XOR bitsum.
- [x] Record expected FHEM model, sensor ID, temperature, humidity, pressure,
  battery state, and original `MN` length for every capture.
- [ ] Obtain at least one negative or malformed capture for protocol rejection.
- [x] Confirm the family nibble `E` from live captures.
- [ ] Confirm the 868.3 MHz versus 868.35 MHz representation and map it to the
  gateway's canonical frequency metadata.
- [x] Confirm 2-FSK, 17.25769 kBd, sync `0x2DD4`, CC1101 FIFO mode, and the
  payload length observed by the current 20-byte ESPHome packet buffer.

## Integrity and framing

- [x] Implement Sum-8 over the first six payload bytes and compare it with
  payload byte 6.
- [x] Implement optional XOR bitsum over the first six payload bytes.
- [x] For protocol 205.1, compare the XOR result with the reversed two nibbles
  stored in the eighth byte.
- [x] Decide how to classify messages that have a valid Sum-8 but an absent or
  invalid optional bitsum without making overlapping firmware variants
  ambiguous.
- [x] Reject malformed hex, unsupported family, invalid Sum-8, invalid required
  bitsum, and invalid payload lengths.
- [x] Ignore only documented trailing CC1101 FIFO padding.
- [x] Prove that protocol 205 payloads do not decode as protocols 125 or 204.
- [x] Prove that both 205 and 205.1 interpretation paths are deterministic for
  their accepted captures.

## Payload decoder

- [x] Add a focused `weather_wh25.py` module.
- [x] Define `WeatherWh25Reading` with:
  - sensor ID;
  - temperature;
  - humidity;
  - pressure;
  - battery state;
- [x] Decode the sensor ID from the FHEM reference field.
- [x] Decode battery state from bit 12 using the FHEM mapping
  (`1` = OK, `0` = low).
- [x] Decode temperature as `((nibble & 3) * 256 + next byte - 400) / 10`.
- [x] Decode humidity from the source humidity byte.
- [x] Decode pressure from the source two-byte field and divide by 10.
- [x] Define physically invalid ranges for unavailable temperature,
  humidity, and pressure.
- [x] Keep mutable readings and battery state out of the stable sender address.
- [x] Use a stable address such as `P205#<sensor-id>` while preserving live
  capture validation as a remaining acceptance requirement.

## Registry integration

- [x] Add protocol 205 to `PROTOCOL_REGISTRY` and handle 205.1 internally.
- [x] Register encoding `weather205`.
- [x] Add known frequency 868.3/868.35 MHz.
- [x] Add recommended role `weather`.
- [x] Register FIFO capture, payload, and identity hooks.
- [x] Set normalized payload lengths from the reference layout, including the
  optional bitsum byte.
- [x] Assign decoder priority after explicit overlap testing with protocols 125
  and 204.
- [x] Keep the implementation experimental and disabled by default initially.
- [x] Add English and German protocol names.

## Home Assistant entities

- [x] Add `weather205` to weather payload setup.
- [x] Create temperature and humidity entities using existing translation keys.
- [x] Create a pressure entity with:
  - atmospheric pressure device class if supported by the Home Assistant baseline;
  - hPa;
  - measurement state class.
- [x] Reuse the existing battery entity and translation.
- [x] Add WH25/WH25A/WH32B model metadata from the validated bitsum state.
- [x] Verify learning, approval, reload, initial restoration, live updates,
  removal, and unapproved behavior.

## Regression tests

- [x] Add positive synthetic and live tests for the Ralf9 205 and 205.1 layouts.
- [x] Assert protocol ID, encoding, stable address, bits, sensor ID, temperature,
  humidity, pressure, and battery.
- [x] Add negative Sum-8 and malformed data tests.
- [x] Add mandatory-bitsum tests for protocol 205.1.
- [x] Add absent-bitsum and mismatched-bitsum tests for protocol 205.
- [x] Add invalid-value tests for humidity and pressure.
- [x] Add identity stability tests while measurements and battery change.
- [x] Add changed-sensor-ID tests that prove a different device is created.
- [x] Add padded 20-byte FIFO tests.
- [x] Add protocol 125 and 204 overlap/non-match tests.
- [x] Add receiver, whitelist, learning, approval, payload dispatch, entity,
  reload, and removal tests.
- [x] Add registry and protocol-matrix drift assertions.

## Documentation and acceptance

- [x] Add protocol 205 to `PROTOCOLS.md` with the exact byte and bit layout.
- [x] Explain the distinction between `SD_WS_205`, protocol 205, and 205.1.
- [x] Update `PROTOCOL_MATRIX.md` implemented, tested, and activation status.
- [x] Add or update the Roadmap milestone.
- [x] Run focused decoder, receiver, learning, and lifecycle tests.
- [x] Run the complete Python test suite and `git diff --check`.
- [x] Validate real protocol-205 `SD_WS_205` captures through ESPHome and
  Home Assistant with plausible temperature, humidity, and pressure.
- [ ] Resolve the battery discrepancy. Current live captures carry bit 12 = `0`,
  which Ralf9 maps to low battery; compare with same-capture FHEM output before
  changing polarity.
- [x] Promote to stable/default enablement after live values and overlap
  behavior have been accepted.

## Acceptance criteria

- [x] FHEM `SD_WS_205` captures are decoded deterministically.
- [ ] Sum-8 and required XOR bitsum behavior are verified.
- [ ] Protocol 205 is distinct from WH31 protocol 125 and WH24/WH65 protocol 204.
- [ ] Battery values match the original sensor/FHEM output; temperature,
  humidity, and pressure already match plausibly.
- [ ] Device identity remains stable across changing measurements.
- [ ] Approved devices expose only the supported weather entities.
