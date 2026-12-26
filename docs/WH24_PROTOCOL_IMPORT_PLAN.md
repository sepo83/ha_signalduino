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

## Implementation progress legend

- ✅ Completed and verified in the current worktree
- 🟡 Implemented but still needs focused/end-to-end validation
- ⏳ Not started or blocked

## Phase 1 — Establish the exact protocol contract

**Status:** 🟡 Reference contract completed; real gateway capture still required. The authoritative RFFHEM definition and decoder behavior were recorded, and the implementation is covered by a reference payload rather than a user-originated live capture.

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
3. Obtain at least one real `MN` capture from the user's 868 MHz gateway.
4. Decode that capture manually or with the reference implementation and record:
   - original FIFO hex bytes and trailing padding;
   - expected normalized bits;
   - expected station identity;
   - expected values for every supported reading;
   - expected checksums.
5. Obtain or create a near-miss capture for negative tests and identify similar protocols that could overlap.

**Exit criterion:** a written protocol definition and a trusted real capture agree on timing, bit layout, identity, CRC, and payload fields. This hardware portion remains open.

## Phase 2 — Determine engine requirements

**Status:** ✅ Completed. Protocol 204 is an `MN` FIFO packet and is not representable as the existing pair-based `MS` protocol. A reusable capture hook was added for protocol formats that already contain decoded bytes.

1. Verify whether protocol 204 is representable by the current pair-based `MS` engine.
2. Identify missing declarative behavior before changing shared code, especially:
   - fixed sync/start framing;
   - repeated frames;
   - nibble/byte conversion or bit inversion;
   - post-demodulation transformations;
   - bit reconstruction;
   - checksum framing;
   - Manchester or other unsupported modulation.
3. If a protocol-local hook is required, keep it in the focused `weather_wh65.py` module.
4. Only extend `protocol_engine.py` when the behavior is reusable and can be tested independently.

**Exit criterion:** the smallest valid integration point is identified without duplicating the decoder pipeline.

## Phase 3 — Implement protocol definition and decoder

**Status:** ✅ Implemented and focused-verified. Registry, protocol-local CRC/payload decoder, stable ID, FHEM `WH24_65B` scaling, and `MN` capture hook exist. Protocol 204 is disabled by default and validated with 16/17-byte plus padded `B20` FIFO captures.

1. Add a dedicated protocol module containing:
   - a typed reading model;
   - stable `device_identity` hook;
   - payload decoder with strict length/format validation;
   - checksum or CRC validation;
   - any protocol-local normalization hook required by the capture;
   - optional `decode_weather_wh65_mn` helper for regression tests.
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

**Status:** ✅ Implemented and focused-verified. Protocol-204 readings use the existing weather sensor path; nine entities are created, translations exist, and the Home Assistant lifecycle test passes.

1. Extend the weather payload typing in `entities/weather.py` to recognize the new reading type.
2. Extend `sensor.py` so approved protocol-204 devices create entities for every supported measurement.
3. Use existing Home Assistant device classes and units where available, including appropriate state classes.
4. Add translations for all new entity kinds in `strings.json` and both `translations/en.json` and `translations/de.json`.
5. Keep unavailable or optional fields from appearing as false values; return `None` when the payload does not provide a reading.
6. Include model, sensor ID, and useful non-sensitive metadata as state attributes only where appropriate.

**Exit criterion:** an approved decoded station produces correctly typed Home Assistant sensors and updates them from runtime payloads.

## Phase 5 — Learning, approval, and lifecycle coverage

**Status:** ✅ Automated lifecycle covered. Protocol 204 now has explicit learning, pending-candidate, approval, role/area, raw-bit restoration, entity setup, listener cleanup, and removal tests. Gateway-scoped identity is covered by the shared multi-gateway regression path.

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

**Status:** 🟡 Automated coverage expanded. Reference payload, 16/17-byte forms, `B20` padding boundaries, malformed FIFO data, CRC rejection, sentinels, invalid physical ranges, stable/changed identity, parser, registry, receiver, and lifecycle regressions pass. A real capture and a future second `MN` protocol overlap case remain open.

Add focused tests for:

- exact real `MN` capture decoding;
- protocol ID, encoding, stable address, command, and raw bits;
- every decoded payload field and expected units;
- checksum/CRC rejection;
- wrong clock and out-of-tolerance patterns; **not applicable to `MN` capture decoding**;
- missing or incompatible sync/start framing; covered by CC1101 packet framing and not represented in Python once `MN` is delivered;
- too-short and too-long frames;
- malformed hexadecimal FIFO data;
- model-discriminator rejection; limited to rejecting a family byte other than `0x24` because the model is not separately encoded;
- invalid ranges and sentinel payloads;
- stable identity across changed measurements and counters;
- repeated frames in one transmission; not represented by the CC1101 FIFO contract, because packet mode emits one aligned packet;
- overlap with existing `MN` capture protocols rather than existing `MS` pulse protocols; currently no competing `MN` protocol exists, so this is a future regression when one is added;
- 868 MHz priority and disabled-by-default status;
- learning, approval, entity setup, update, reload, and removal.

**Exit criterion:** both protocol-level and end-to-end lifecycle regressions pass, including negative cases.

## Phase 7 — Documentation and status

**Status:** ✅ Completed for the implemented feature. Protocol, architecture, testing, roadmap, README, and changelog documentation are aligned; a future live-capture result can be added without changing the architecture.

After implementation and validation, update:

- `docs/PROTOCOLS.md` with protocol 204 timing, payload, identity, and limitations;
- `docs/ARCHITECTURE.md` with the new current protocol module and supported readings;
- `docs/ROADMAP.md` with the completed milestone and actual test baseline;
- `README.md` only with user-facing support and setup implications;
- `CHANGELOG.md` with the user-visible addition;
- `docs/TESTING.md` if a new validation path is required.

Document the relearning and approval requirement: the FHEM device definition and UI attributes are not migrated automatically.

## Phase 8 — Validation

**Status:** 🟡 Automated validation completed; hardware and release hardening remain. All **147 Python tests** pass. The 868 MHz example passes `esphome config` with the 20-byte `B20` packet width and temporary test secrets. `python -m compileall` and `git diff --check` pass. The remaining validation is a real gateway capture and an optional firmware compile.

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

## Verified pre-implementation findings

- The FHEM forum post `msg=1212517` confirms that the original contributor added 2-FSK support around Ralf9's protocol-204 WH24/WH25 path and subsequently contributed protocol 211 for WH31.
- `SD_WS_204` is the exact RFFHEM protocol name/model path. Protocol `204` is a real SIGNALduino protocol, with `W204#` dispatch to `SD_WS`, `match '^24.*'`, sync `2DD4`, 2-FSK, 17,257.69 baud, and CC1101 FIFO mode.
- The original radio configuration is `WH24_WH25__B20_N1_17241`. The 868 MHz ESPHome example therefore must use CC1101 packet/FIFO mode and emit the established `MN;D=<hex>` wire format, not the `MS` pulse-pair formatter.
- Protocol 204 accepts a 16-byte packet and optionally a 17th checksum/sum byte. Byte 0 is `0x24`, byte 1 is the sensor ID, byte 15 is the CRC-8 byte, and the optional byte 16 is a simple 8-bit sum. The original Ralf9 code validates CRC but only logs a mismatch in the optional sum.
- The original 14_SD_WS decoder assigns the name `SD_WS_204` and extracts temperature, humidity, battery, wind direction, raw wind, gust, rain counter, UV index, and light value.
- With `attr ... model WH24_65B`, the FHEM code deliberately selects the WH65B interpretation: wind raw is multiplied by `0.06375`, gust by `0.51`, and rain counter by `0.254`.
- The battery bit interpretation must follow the original 204 decoder: bit 28 equals 1 means battery OK.

## Current implementation status

Protocol 204 is implemented end-to-end with `MN` as an additional supported message type, a dedicated CC1101 `B20` FIFO configuration on 868.35 MHz, a protocol-local payload/CRC hook, stable sender identity, automated learning/approval/removal coverage, and nine Home Assistant weather entities. The FHEM `alias`, `room`, `group`, and `appOptions` are intentionally not imported automatically. Automated validation passes; only real hardware capture validation and the optional firmware compile remain before considering removal of the experimental/default-off status.
