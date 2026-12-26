# Plan: Add FHEM `SD_WS_204` / `WH24_65B` Protocol Support

## Goal

Add reception and decoding support for the 868 MHz weather station previously defined in FHEM as:

```text
define weatherstation SD_WS SD_WS_204
attr weatherstation model WH24_65B
```

The implementation must follow the existing registry, decoder-engine, learning, approval, payload, and entity architecture. FHEM UI attributes such as `alias`, `room`, `group`, and `appOptions` are not imported as protocol data; equivalent names, areas, and entities are configured or approved in Home Assistant.

## Constraints

- Do not add protocol-specific branches to `event.py` or the receiver.
- Keep ESPHome protocol-neutral; no WH24 decoding belongs in the C++ component.
- Keep a new protocol disabled by default until positive captures, negative tests, and overlap checks are complete.
- Use stable sender identity from immutable station/address fields only.
- Do not persist mutable measurements in the device identity.
- Treat the supplied FHEM definition as context, not as an RF capture or proof of the exact current payload.
- Update current architecture and status documentation after validated implementation.

## Phase 1 — Establish the exact protocol contract

1. Locate the authoritative SIGNALduino/RFFHEM definition for protocol `204`, including:
   - protocol ID and preamble;
   - frequency;
   - modulation and pulse timing;
   - zero/one/sync/start patterns;
   - minimum and maximum bit lengths;
   - reconstruction/padding/post-demodulation behavior;
   - `WH24_65B` model discriminator.
2. Locate the matching `14_SD_WS.pm` decoder behavior, including:
   - stable station ID layout;
   - temperature encoding;
   - humidity encoding;
   - battery state;
   - any wind, rain, gust, pressure, light, UV, or other fields transmitted by this model;
   - checksum or CRC algorithm;
   - invalid and sentinel values.
3. Obtain at least one real `MS` capture from the user's 868 MHz gateway.
4. Decode that capture manually or with the reference implementation and record:
   - original pulse patterns and `D` sequence;
   - expected normalized bits;
   - expected station identity;
   - expected values for every supported reading;
   - expected checksums.
5. Obtain or create a near-miss capture for negative tests and identify similar protocols that could overlap.

**Exit criterion:** a written protocol definition and a trusted real capture agree on timing, bit layout, identity, CRC, and payload fields.

## Phase 2 — Determine engine requirements

1. Verify whether protocol 204 is representable by the current pair-based `MS` engine.
2. Identify missing declarative behavior before changing shared code, especially:
   - fixed sync/start framing;
   - repeated frames;
   - nibble/byte conversion or bit inversion;
   - post-demodulation transformations;
   - bit reconstruction;
   - checksum framing;
   - Manchester or other unsupported modulation.
3. If a protocol-local hook is required, keep it in a focused module such as `weather204.py`.
4. Only extend `protocol_engine.py` when the behavior is reusable and can be tested independently.

**Exit criterion:** the smallest valid integration point is identified without duplicating the decoder pipeline.

## Phase 3 — Implement protocol definition and decoder

1. Add a dedicated protocol module containing:
   - a typed reading model;
   - stable `device_identity` hook;
   - payload decoder with strict length/format validation;
   - checksum or CRC validation;
   - any protocol-local normalization hook required by the capture;
   - optional `decode_weather204_ms` helper for regression tests.
2. Add protocol `204` to `PROTOCOL_REGISTRY` with:
   - a clear English UI name and German label;
   - encoding label;
   - known frequency `868350000`;
   - verified timing;
   - verified bit-length range;
   - `weather` role;
   - explicit experimental status;
   - `enabled_by_default=False` initially;
   - deterministic decoder priority based on overlap analysis.
3. Ensure sensor ID/address remains stable when temperature, humidity, battery, counters, or other measurements change.
4. Expose only payload values that the WH24_65B frame actually proves; unknown fields remain absent rather than guessed.

**Exit criterion:** the engine returns one canonical `DecodedFrame` for a valid WH24 capture and rejects invalid frames.

## Phase 4 — Home Assistant payload and entities

1. Extend the weather payload typing in `entities/weather.py` to recognize the new reading type.
2. Extend `sensor.py` so approved protocol-204 devices create entities for every supported measurement.
3. Use existing Home Assistant device classes and units where available, including appropriate state classes.
4. Add translations for all new entity kinds in `strings.json` and both `translations/en.json` and `translations/de.json`.
5. Keep unavailable or optional fields from appearing as false values; return `None` when the payload does not provide a reading.
6. Include model, sensor ID, and useful non-sensitive metadata as state attributes only where appropriate.

**Exit criterion:** an approved decoded station produces correctly typed Home Assistant sensors and updates them from runtime payloads.

## Phase 5 — Learning, approval, and lifecycle coverage

1. Verify protocol 204 appears in the whitelist UI and is ordered as an 868 MHz protocol.
2. Test discovery during an active learning window.
3. Test that learning stores a pending candidate without creating entities.
4. Test approval, configured role, and area assignment.
5. Test repeated transmissions using the same device key despite changing measurements.
6. Test reload/restart state reconstruction from approved `raw_bits`.
7. Test device removal and cached payload cleanup.
8. Verify the same station received through two gateways remains gateway-scoped and separate.

**Exit criterion:** the station follows the same learning and approval lifecycle as existing weather protocols.

## Phase 6 — Regression and negative tests

Add focused tests for:

- exact real `MS` capture decoding;
- protocol ID, encoding, stable address, command, and raw bits;
- every decoded payload field and expected units;
- checksum/CRC rejection;
- wrong clock and out-of-tolerance patterns;
- missing or incompatible sync/start framing;
- too-short and too-long frames;
- unknown pulse patterns;
- model-discriminator rejection;
- invalid ranges and sentinel payloads;
- stable identity across changed measurements and counters;
- repeated frames in one transmission;
- overlap with existing protocols;
- 868 MHz priority and disabled-by-default status;
- learning, approval, entity setup, update, reload, and removal.

**Exit criterion:** both protocol-level and end-to-end lifecycle regressions pass, including negative cases.

## Phase 7 — Documentation and status

After implementation and validation, update:

- `docs/PROTOCOLS.md` with protocol 204 timing, payload, identity, and limitations;
- `docs/ARCHITECTURE.md` with the new current protocol module and supported readings;
- `docs/ROADMAP.md` with the completed milestone and actual test baseline;
- `README.md` only with user-facing support and setup implications;
- `CHANGELOG.md` with the user-visible addition;
- `docs/TESTING.md` if a new validation path is required.

Document the relearning and approval requirement: the FHEM device definition and UI attributes are not migrated automatically.

## Phase 8 — Validation

Run in this order after all writes are confirmed:

1. affected protocol tests;
2. entity, learning, receiver, and lifecycle tests;
3. complete Python test suite:

```sh
python -m unittest discover -s tests -p 'test_*.py'
```

4. `python -m compileall` for the integration when relevant;
5. `git diff --check`;
6. review the complete diff for privacy, identity, and unrelated changes.

ESPHome `config` validation is required only if the 868 MHz example or the message contract is changed. The expected WH24 work is protocol-local Home Assistant work and should not require firmware changes.

## Inputs still needed from the user

- one or more current raw `MS` captures from the WH24 station, preferably from the Home Assistant/ESPHome event or FHEM logs;
- the model's currently known readings for at least one capture;
- confirmation whether the station is a full `WH24`/`WH65` console or only a temperature/humidity outdoor sensor model;
- clarification on whether all measurements are expected immediately or only the fields available in the confirmed 204 payload.

Until the raw capture is available, implementation should not begin because pulse timing, bit layout, checksum, station identity, and exact sensor support cannot be verified safely.
