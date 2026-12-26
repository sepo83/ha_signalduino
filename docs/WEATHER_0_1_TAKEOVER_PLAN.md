# Weather 0.1 Complete RFFHEM Takeover Plan

## Status and scope

This is an implementation plan only. No runtime behavior is changed by this document.

The goal is to replace the current, partially implemented `Weather 0.1` behavior with the behavior defined by the original SIGNALduino/RFFHEM receive path. The takeover must cover pulse demodulation, RFFHEM framing, client payload interpretation, stable Home Assistant identity, entities, persistence-sensitive behavior, and regression coverage.

The implementation must preserve the integration architecture: protocol-neutral reception in `receiver.py`, registry metadata in `protocols.py`, generic demodulation in `protocol_engine.py`, and protocol-specific behavior in `weather0_1.py`.

## Reproducible reference baseline

Use the following upstream revisions only as behavioral references and reimplement the behavior in idiomatic Python. Do not copy Perl routines verbatim.

- Ralf9/SIGNALduino firmware: `2fc2c8a718cd232ca8ce24c426784e720fcc7167`
- RFD-FHEM/RFFHEM: `8b71e510d671682df07466ef58becda159698732`
- fhem/fhem-mirror, client module `14_CUL_TCM97001.pm`: `33bab885ea243c5cb3a8e3f214e18726f11aaa14`

Relevant upstream locations:

1. `lib/FHEM/Devices/SIGNALduino/SD_Protocols/Data.pm`, protocol `0.1`.
2. `FHEM/00_SIGNALduino.pm`, `Parse_MS` demodulation, padding, and dispatch.
3. `FHEM/14_CUL_TCM97001.pm`, CRC checks and model parsers reached after protocol `0.1` framing.
4. Ralf9/SIGNALduino's firmware establishes the source `MS` capture format; it does not own the RFFHEM payload model selection.

The protocol definition and decoder must be documented as an RFFHEM/SIGNALduino behavior transfer, not as an independently invented Auriol/Mebus format.

## Source behavior to preserve

### Pulse definition

Protocol `0.1` uses:

- known frequency: 433.92 MHz;
- clock resolved from the capture (`clockabs = -1` in RFFHEM, no fixed 400 us absolute clock);
- one pulse pair: `(1, -12)`;
- zero pulse pair: `(1, -6)`;
- sync pulse pair: `(1, -26)`;
- accepted data length: 24 through 32 demodulated bits;
- trailing zero padding to a multiple of 8 bits after the length check;
- preamble `s` and postamble `00` when constructing the CUL client message.

The existing registry's fixed `clockabs=400` and sync factor `25` do not exactly represent the source definition. The final implementation must use the real captured clock pattern and only use timing tolerance where the source and live fixtures require it.

Overflow is present on valid RFFHEM captures and must not be rejected for this protocol.

### RFFHEM framing

After pulse demodulation, preserve the raw bit count for source-level framing tests, then construct the effective CUL payload exactly as RFFHEM does:

1. pad the raw bits on the right with zeroes to a byte boundary (`paddingbits=8`);
2. convert the padded bits to hexadecimal without losing leading zeroes;
3. append the CUL postamble `00`;
4. interpret the message through the applicable `CUL_TCM97001` model branches.

The postamble is framing metadata for payload interpretation. It must not become sender identity or be persisted as if it were transmitted data.

A 24-bit raw frame therefore reaches the 8-character CUL branch. A 25–32-bit raw frame is padded to 32 bits and reaches the 10-character CUL branch. Weather 0.1 must not accidentally route into the 12-character humidity/weather branches used by other protocol definitions.

### Model selection for an unknown sensor

The original client relies on configured FHEM model attributes when available. Home Assistant currently has no equivalent model override in the receive pipeline. For unknown/unconfigured senders, apply deterministic inference in original branch order:

1. **24-bit frame:** prefer the `ABS700` interpretation. Preserve the `TCM97...` interpretation as a supported branch for explicit future model selection or a deliberately testable fallback, but do not allow it to overwrite a valid ABS700 classification.
2. **28–32-bit frame:** test the Mebus checksum first. A valid Mebus CRC produces model `Mebus`.
3. If Mebus does not match, use the original AURIOL temperature-only interpretation and produce model `AURIOL`.
4. Reject frames whose selected model produces an out-of-range temperature. Do not invent a generic humidity result for a failed branch.

The implementation may return a single explicit result object; payload decoding must not guess among multiple accepted models after the fact.

### 24-bit ABS700 branch

Preserve the original interpretation:

- sensor ID: first byte;
- temperature: nibbles 2–3 interpreted as the absolute value with the sign bit from nibble 2, plus nibble 5 as tenths;
- battery: original status is derived from bit 3 of nibble 4 and then inverted as defined by the FHEM branch;
- mode: original nibble-4 mode bit;
- no channel, humidity, or trend;
- temperature must be between -30 C and 60 C.

### 24-bit TCM97... branch

Preserve the original interpretation for an explicitly identified TCM sensor:

- sensor ID: first byte;
- 10-bit signed temperature from the packed nibbles;
- negative marker: the two low bits of nibble 2 equal `3`;
- temperature divided by 10;
- battery and manual/automatic mode bits exactly as in the original branch;
- no channel, humidity, or trend;
- temperature must be between -30 C and 60 C.

Because an unknown frame follows ABS700 first in the original module, TCM inference should be represented as a separate, testable decoder branch rather than an always-competing heuristic.

### Mebus branch

Preserve all fields exactly:

- CRC nibble is nibble 0;
- CRC calculation uses nibbles 1 through 6: sum minus 1, modulo 16;
- sensor ID is nibbles 1 and 2;
- temperature is nibbles 3, 4, and 5, masked to 10 bits;
- negative temperature is signaled by `(nibble 3 & 0xC) == 0xC` and uses the original 10-bit two's-complement conversion;
- channel is `(nibble 6 & 0xC) >> 2`;
- battery is `(nibble 6 & 0x2) >> 1`;
- manual mode is `nibble 6 & 0x1`;
- no humidity or trend;
- temperature must be between -30 C and 60 C.

The current 28-bit live frame `99B03D6000` verifies as Mebus CRC 0x9, ID 0x9B, temperature 6.1 C, channel 1, battery OK, automatic mode. CRC failure must never be accepted merely because the ID and temperature appear plausible.

### AURIOL branch

Preserve the original temperature-only interpretation:

- sensor ID is the first byte;
- temperature is nibbles 3–5 masked to 11 bits;
- a set sign bit is the original 11-bit negative representation and must be converted with the source's two's-complement rule;
- battery comes from bit 3 of nibble 2;
- mode comes from bit 2 of nibble 2;
- channel is the original fixed value 0;
- trend comes from the low two bits of nibble 7: `01` falling, `10` rising, all other values steady;
- no humidity;
- temperature must be between -30 C and 60 C.

The live capture added by the partial work, which decodes to padded message `39B05560...`, is not Mebus: its Mebus CRC is invalid. It must be classified as AURIOL, with stable ID 0x39 and the AURIOL status fields, rather than forcing ID 0x9B by shifting bits.

## Findings in the current partial implementation

The plan starts from the commits already present above `v0.2.0`; it does not discard or re-derive work blindly.

1. `weather0_1.py` is currently incomplete and raises an `IndentationError` because a second branch is empty.
2. `_mebus_crc_ok` is referenced but not defined.
3. `Weather0_1Reading` no longer satisfies its callers: construction includes `model`, but the dataclass does not define it.
4. Existing addresses and tests were changed from the first eight bits to a payload-derived ID, but the implementation never completed model-aware identity in a runnable state.
5. The CRC-valid live capture was split according to the intended RFFHEM Mebus shape, but its expected channel is currently wrong (`3` instead of source value `1`).
6. The added shifted-prefix capture is assigned a Mebus interpretation despite failing the Mebus CRC. It is the AURIOL fallback shape.
7. The synthetic humidity test is not a behavior represented by protocol 0.1 and must be removed or moved to the protocol that actually carries that payload.
8. `ProtocolSpec.padding_bits` currently means “strip this many leading bits” in `protocol_engine.py`, while RFFHEM's 0.1 `paddingbits=8` means “right-pad to a multiple of 8.” Do not set `8` on the spec until the generic semantics are explicitly corrected or a protocol-local framing adapter is used.
9. Sensor setup has begun to create humidity entities conditionally, but the protocol 0.1 model still assumes fields that are not optional across all source branches.
10. Several learning, lifecycle, and receiver assertions were updated to the new address without testing the full stable identity format, including model names.
11. The branch is not test-green. The first implementation step is therefore recovery to a small, compilable baseline before expanding coverage.

## Planned implementation sequence

### 1. Recover the working baseline

- Restore `weather0_1.py` to syntactically valid Python while retaining any useful intent from commits `b5c1bb8`, `95b7309`, and `947dd10`.
- Add no new behavior during this recovery step.
- Establish a temporary neutral decoder result for the existing valid RFFHEM Mebus fixture, then make the affected tests compile.
- Run the weather and receiver tests after the recovery so later failures reflect behavior rather than syntax.

Acceptance: importing `ha_signalduino.weather0_1` succeeds and all existing unaffected tests can execute.

### 2. Define a protocol-level payload contract

Replace the partially inferred payload shape with one explicit `Weather0_1Reading` contract containing:

- `model` (`ABS700`, `TCM97...`, `Mebus`, or `AURIOL`);
- `sensor_id`;
- `channel` with `None` for models that have no channel;
- `temperature`;
- `battery_ok`;
- `manual_mode` with `None` if unavailable in the selected model;
- `trend` with `None` if unavailable;
- `humidity` retained as `None` only as a compatibility-safe 0.1 interface, unless entity code is refactored to avoid this field entirely.

Document which values are guaranteed and which are model-specific. Do not overload the `command` field with decoded state beyond the existing full raw bits contract.

### 3. Reimplement exact CUL framing helpers

In `weather0_1.py`, introduce small helpers for:

- strict bit-string validation;
- right-padding to a multiple of 8 bits without changing the raw `DecodedFrame.bits`;
- conversion to a fixed-width nibble tuple with the conceptual postamble `00`;
- temperature and battery/status extraction where independently testable;
- Mebus CRC validation;
- deterministic branch selection.

Keep these helpers private. Avoid importing the RFFHEM registry into the decoder at module import time, preserving the current circular-import-safe adapter pattern.

### 4. Implement all protocol-0.1 model branches

Implement the ABS700, TCM97..., Mebus, and AURIOL behavior described above. Return `None` for malformed, unsupported, ambiguous-without-valid-rule, or out-of-range input.

Branch order must be testable and fixed. Unknown 24-bit frames follow ABS700. CRC-valid Mebus frames win before AURIOL. CRC-invalid Mebus-shaped frames follow AURIOL. No 0.1 branch may return humidity.

### 5. Correct stable device identity

Build identity only from immutable, decoded classification fields:

```text
P0.1#<model>:<ID>
```

Examples:

- `P0.1#Mebus:9B`
- `P0.1#AURIOL:39`
- model-specific 24-bit identities based on their first-byte ID.

Requirements:

- temperature, humidity, battery, mode, trend, channel, and raw command do not affect the key except when the source protocol proves a field is part of the ID;
- the model is part of the identity to prevent accidental merging of equal IDs decoded by different formats;
- `DecodedFrame.bits` and `command` retain the raw demodulated bits;
- identity hook failure produces no decoded frame;
- repeated measurements from one sensor retain one `device_key`.

This intentionally replaces the old `bits[:8]` identity. The migration policy must be explicit: existing v0.2 approvals using `weather0.1_P0.1#...` are not normalized automatically under the repository's fresh-install/current-schema boundary. A release note and protocol documentation must say affected users must relearn/reapprove the sensor.

### 6. Correct the protocol registry definition

Update the `0.1` `ProtocolSpec` to match the source:

- remove the fixed 400 us `clockabs` assumption or extend the engine with an explicit “auto clock from CP” representation;
- use sync factor 26;
- retain zero/one factors 6 and 12;
- retain lengths 24–32;
- use 433.92 MHz;
- update the user-facing name from the narrow “Auriol / Mebus v2” label only if the supported 24-bit and AURIOL families require a more accurate generic label, then update English/German mappings and translation tests;
- keep the protocol experimental unless complete positive, negative, overlap, learning, and entity tests justify changing its status;
- preserve its current decoder priority only after overlap testing; do not assume 0.1 and 0.4 precedence from timing metadata alone.

Do not reinterpret `padding_bits` as right-padding in only this protocol. Decide one of these approaches during implementation:

- preferred: fix `ProtocolSpec.padding_bits` and `protocol_engine.py` to model RFFHEM's trailing alignment semantics, update protocol documentation, and add generic engine tests;
- fallback: leave generic engine framing unchanged and perform byte alignment only in `weather0_1.py`, with a comment that demodulated length remains pre-padding.

The preferred approach requires checking that no current spec depends on the incorrect “remove leading bits” behavior before changing it globally.

### 7. Adapt Home Assistant entities

Update `entities/weather.py` and `sensor.py` only as needed for the model-aware contract:

- temperature remains a temperature sensor;
- battery remains an enum sensor;
- do not create a humidity entity for Weather 0.1 because no current 0.1 RFFHEM branch provides it;
- treat channel, manual mode, and trend as optional and expose only values present for the selected model;
- include the decoded model in device/entity metadata or state attributes where it is useful for diagnostics;
- ensure the initial persisted reading, first live reading, reload, and removal all work with each model shape;
- preserve 0.4 behavior independently.

`raw_bits` remains the source payload for restart/reload. Reload must select the same model and identity from the same bits.

### 8. Build reference fixtures and unit tests

Add a dedicated Weather 0.1 reference fixture matrix, preferably in `tests/fixtures` plus focused test modules. Include source comments and expected values, not source code copies.

Required vectors:

1. Existing 28-bit Mebus live capture (`9B`, 6.1 C).
2. Existing shifted-prefix AURIOL capture (ID `39`, 8.5 C, Mebus CRC invalid).
3. The three RFFHEM Data.pm captures for protocol 0.1, or equivalent exact `MS` captures already recorded from the source.
4. A synthetic 24-bit ABS700 payload with positive temperature, negative temperature, mode, and battery states.
5. A synthetic 24-bit TCM97 payload that explicitly targets the TCM branch.
6. Mebus CRC-valid and one-bit-corrupted CRC-invalid pairs.
7. Mebus positive and negative temperatures, including boundary behavior.
8. AURIOL positive and negative 11-bit temperatures and trend mappings `01`, `10`, and others.
9. 24/25/28/32-bit framing boundaries and 23/33-bit rejection.
10. Invalid characters, empty payloads, wrong framing, and implausible temperatures.
11. Stable identity across changing temperature, battery, mode, trend, and channel fields where applicable.
12. Equal IDs across different model classifications producing distinct device keys.
13. Clock and sync near-miss tests proving the exact registry definition without accepting adjacent protocols accidentally.
14. Overflow remains accepted.

Test decoded bits, model, raw identity, `command`, every payload field, and model-specific absent fields separately.

### 9. Update integration-level coverage

Revise and extend:

- `tests/test_weather0_1.py` for model/payload behavior;
- `tests/test_weather0_1_engine.py` for timing, framing, identity, and registry behavior;
- `tests/test_receiver.py` for receiver payload dispatch and canonical address values;
- `tests/test_learning.py` for candidate and approval keys;
- lifecycle tests for entity creation, cached readings, reload, and removal;
- translation tests only if the visible protocol label changes;
- sensor tests to prove no 0.1 humidity entity and optional model attributes do not crash 0.4.

Add a test that a CRC-invalid Mebus candidate is decoded as AURIOL, not rejected and not retargeted to another sensor ID.

### 10. Address persistence and release communication

Review stored `approved_devices` shape against the canonical new `address` value. Do not add legacy key matching because repository policy explicitly excludes legacy normalization.

Update:

- `CHANGELOG.md` with the corrected protocol behavior and identity change;
- `README.md` only with user-impacting relearning instructions;
- `docs/PROTOCOLS.md` with 0.1 model and framing details;
- `docs/ARCHITECTURE.md` if payload/framing behavior changes the generic extension boundary;
- `docs/ROADMAP.md` with this takeover as a separately tracked milestone and final status after validation;
- protocol labels/translations if names change.

Do not mark the roadmap item complete until the acceptance criteria below pass.

## Validation and acceptance criteria

Run validation in this order:

1. Weather-specific unit tests after each implementation step.
2. Receiver, learning, entity, lifecycle, and translation tests affected by the identity/payload model.
3. Python bytecode compilation for the changed modules.
4. Complete suite: `python -m unittest discover -s tests -p 'test_*.py'`.
5. `git diff --check`.
6. Review `git diff` for accidental changes in the pre-existing three commits.
7. Final protocol overlap check using all exact positive and negative fixtures.

The takeover is complete only when:

- `weather0_1.py` is syntactically valid;
- pulse timing equals the RFFHEM 0.1 definition or has capture-backed, documented tolerance;
- raw lengths 24–32 and byte padding/postamble semantics are exact;
- Mebus CRC is enforced and the original status fields match reference vectors;
- ABS700, TCM97..., Mebus, and AURIOL branches are each independently tested;
- no protocol 0.1 input is decoded as humidity;
- shifted AURIOL and Mebus frames retain stable but distinct model-aware identities;
- approved-device learning, restart/reload, dispatch, and removal use the new identity consistently;
- the identity change and required relearning are documented;
- the complete Python suite passes;
- `git diff --check` passes;
- unresolved ambiguity or generic-engine framing limitations are recorded explicitly rather than hidden behind permissive decoding.

## Non-goals

- Do not move protocol-specific behavior into `event.py` or `receiver.py`.
- Do not move RFFHEM timing behavior into ESPHome C++.
- Do not enable unsupported `MU` or `MC` reception.
- Do not copy the complete multi-model FHEM module; only behavior reachable from RFFHEM protocol 0.1 belongs in this scope.
- Do not extend Weather 0.1 to unrelated protocols such as 0.2, 0.3, 0.4, or 7.1.
- Do not restore old persisted device keys automatically.
- Do not use raw payload values as authenticated identity.
