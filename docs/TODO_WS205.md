# SD_WS_205 / WH25 Protocol Import TODO

Reference implementation: Ralf9 `SIGNALduinoAdv_FHEM`, protocol 205 in
`FHEM/lib/signalduino_protocols.pm`, `FHEM/00_SIGNALduinoAdv.pm`, and
`FHEM/14_SD_WS.pm`.

## Scope and compatibility

- [ ] Treat FHEM model `SD_WS_205` as protocol 205 and not as WH31 protocol 125.
- [ ] Support the Ralf9 variants identified as WH25, WH25A, and WH32B.
- [ ] Distinguish protocol `205` (without mandatory bitsum/XOR) from `205.1`
  (WH25A firmware with required bitsum/XOR).
- [ ] Decide whether the Home Assistant registry uses one protocol 205 with a
  payload variant flag or two explicit registry IDs.
- [ ] Keep the protocol disabled by default until real captures, overlap tests,
  identity tests, and Home Assistant lifecycle validation are complete.

## Capture evidence

- [ ] Obtain at least one raw `MN` capture from the user's `wk_wetter` /
  `SD_WS_205` sensor.
- [ ] Preserve at least three valid captures covering changing temperature,
  humidity, pressure, battery state, and repeated transmissions.
- [ ] Preserve captures from both relevant variants:
  - seven-byte WH25/WH32B payload without mandatory bitsum;
  - eight-byte WH25A payload with reversed-nibble XOR bitsum.
- [ ] Record expected FHEM model, sensor ID, temperature, humidity, pressure,
  battery state, and original `MN` length for every capture.
- [ ] Obtain at least one negative or malformed capture for protocol rejection.
- [ ] Confirm the family byte/prefix starting with `E` from live captures.
- [ ] Confirm the 868.3 MHz versus 868.35 MHz representation and map it to the
  gateway's canonical frequency metadata.
- [ ] Confirm 2-FSK, 17.25769 kBd, sync `0x2DD4`, CC1101 FIFO mode, and the
  payload length observed by the current 20-byte ESPHome packet buffer.

## Integrity and framing

- [ ] Implement Sum-8 over the first six payload bytes and compare it with
  payload byte 6.
- [ ] Implement optional XOR bitsum over the first six payload bytes.
- [ ] For protocol 205.1, compare the XOR result with the reversed two nibbles
  stored in the eighth byte.
- [ ] Decide how to classify messages that have a valid Sum-8 but an absent or
  invalid optional bitsum without making overlapping firmware variants
  ambiguous.
- [ ] Reject malformed hex, unsupported family, invalid Sum-8, invalid required
  bitsum, and invalid payload lengths.
- [ ] Ignore only documented trailing CC1101 FIFO padding.
- [ ] Prove that protocol 205 payloads do not decode as protocols 125 or 204.
- [ ] Prove that both 205 and 205.1 interpretation paths are deterministic for
  their accepted captures.

## Payload decoder

- [ ] Add a focused `weather_wh25.py` module.
- [ ] Define `WeatherWh25Reading` with:
  - sensor ID;
  - temperature;
  - humidity;
  - pressure;
  - battery state;
- [ ] Decode the sensor ID from the FHEM reference field after confirming it
  against live captures.
- [ ] Decode battery state from bit 12 using the FHEM mapping
  (`1` = OK, `0` = low).
- [ ] Decode temperature as `((nibble & 3) * 256 + next byte - 400) / 10`.
- [ ] Decode humidity from the source humidity byte.
- [ ] Decode pressure from the source two-byte field and divide by 10.
- [ ] Define sentinel or physically invalid ranges for unavailable temperature,
  humidity, and pressure.
- [ ] Keep mutable readings and battery state out of the stable sender address.
- [ ] Use a stable address such as `P205#<sensor-id>` after confirming that the
  sensor ID is sufficient across all supported variants.

## Registry integration

- [ ] Add protocol 205 or explicit 205/205.1 entries to `PROTOCOL_REGISTRY`.
- [ ] Register encoding `weather205`.
- [ ] Add known frequency 868.3/868.35 MHz.
- [ ] Add recommended role `weather`.
- [ ] Register FIFO capture, payload, and identity hooks.
- [ ] Set normalized payload lengths from confirmed captures, including the
  optional bitsum byte.
- [ ] Assign decoder priority after explicit overlap testing with protocols 125
  and 204.
- [ ] Keep the implementation experimental and disabled by default initially.
- [ ] Add English and German protocol names.

## Home Assistant entities

- [ ] Add `weather205` to weather payload setup.
- [ ] Create temperature and humidity entities using existing translation keys.
- [ ] Create a pressure entity with:
  - atmospheric pressure device class if supported by the Home Assistant baseline;
  - hPa;
  - measurement state class.
- [ ] Reuse the existing battery entity and translation.
- [ ] Add WH25/WH25A/WH32B model metadata based only on validated variants.
- [ ] Verify learning, approval, reload, initial restoration, live updates,
  removal, and unapproved behavior.

## Regression tests

- [ ] Add positive tests for all preserved captures.
- [ ] Assert protocol ID, encoding, stable address, bits, sensor ID, temperature,
  humidity, pressure, and battery.
- [ ] Add negative Sum-8 and malformed hex tests.
- [ ] Add mandatory-bitsum tests for protocol 205.1.
- [ ] Add absent-bitsum and mismatched-bitsum tests for protocol 205.
- [ ] Add boundary and sentinel tests for temperature, humidity, and pressure.
- [ ] Add identity stability tests while measurements and battery change.
- [ ] Add changed-sensor-ID tests that prove a different device is created.
- [ ] Add padded 20-byte FIFO tests.
- [ ] Add protocol 125 and 204 overlap/non-match tests.
- [ ] Add receiver, whitelist, learning, approval, payload dispatch, entity,
  reload, and removal tests.
- [ ] Add registry and protocol-matrix drift assertions.

## Documentation and acceptance

- [ ] Add protocol 205 to `PROTOCOLS.md` with the exact byte and bit layout.
- [ ] Explain the distinction between `SD_WS_205`, protocol 205, and 205.1.
- [ ] Update `PROTOCOL_MATRIX.md` implemented, tested, and activation status.
- [ ] Add or update the Roadmap milestone.
- [ ] Run focused decoder, receiver, learning, and lifecycle tests.
- [ ] Run the complete Python test suite and `git diff --check`.
- [ ] Validate at least one real WH25/WH25A/WH32B capture through ESPHome,
  learning, approval, and Home Assistant entities.
- [ ] Promote to stable/default enablement only after live values and overlap
  behavior have been accepted.

## Acceptance criteria

- [ ] FHEM `SD_WS_205` capture is decoded deterministically.
- [ ] Sum-8 and required XOR bitsum behavior are verified.
- [ ] Protocol 205 is distinct from WH31 protocol 125 and WH24/WH65 protocol 204.
- [ ] Temperature, humidity, pressure, and battery values match the original sensor.
- [ ] Device identity remains stable across changing measurements.
- [ ] Approved devices expose only the supported weather entities.
