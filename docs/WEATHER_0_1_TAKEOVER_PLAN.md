# Weather 0.1 Complete RFFHEM Takeover Plan

## Status and scope

The initial takeover is implemented in `weather0_1.py`, `protocols.py`, `entities/weather.py`, and the Weather 0.1 tests. This document records the reference, implementation decisions, remaining validation, and release impact.

The goal is behavior equivalent to the RFFHEM/SIGNALduino receive path for protocol `0.1`, while preserving the integration architecture: pulse demodulation in `protocol_engine.py`, registry metadata in `protocols.py`, protocol-specific payload interpretation in `weather0_1.py`, and protocol-neutral dispatch in `receiver.py`.

## Reference baseline

Behavioral reference revisions:

- Ralf9/SIGNALduino `2fc2c8a718cd232ca8ce24c426784e720fcc7167`
- RFD-FHEM/RFFHEM `8b71e510d671682df07466ef58becda159698732`
- fhem/fhem-mirror `33bab885ea243c5cb3a8e3f214e18726f11aaa14`

Relevant source locations:

1. RFFHEM `lib/FHEM/Devices/SIGNALduino/SD_Protocols/Data.pm`, protocol `0.1`.
2. RFFHEM `FHEM/00_SIGNALduino.pm`, MS demodulation, padding, and dispatch.
3. FHEM `FHEM/14_CUL_TCM97001.pm`, checksums and payload branches.

Perl routines are behavioral references and are not copied verbatim.

## Pulse and framing contract

Protocol `0.1` uses:

- 433.92 MHz;
- clock resolved from the capture (`clockabs = -1` upstream);
- one `(1, -12)`;
- zero `(1, -6)`;
- sync `(1, -26)`;
- 24–32 demodulated data bits;
- trailing zero padding to a multiple of 8 bits;
- CUL preamble `s` and postamble `00`.

The generic engine preserves the raw demodulated bits and their pre-padding length. The payload adapter performs RFFHEM-compatible trailing byte padding. `padding_bits` in `protocol_engine.py` had different legacy semantics and is intentionally not used for this protocol.

Overflow is accepted because valid RFFHEM fixtures contain it. A 24-bit raw frame reaches the 8-character CUL branch. A 25–32-bit raw frame is right-padded to 32 data bits and reaches the 10-character CUL branch.

## Payload model selection

### 24-bit messages

An unknown 24-bit sender follows the ABS700 branch first:

- ID: first byte;
- temperature: nibbles 2–3 masked to seven bits, plus nibble 5 as tenths;
- negative marker: bit 3 of nibble 2;
- battery state: bit 3 of nibble 4, inverted exactly as described by the source branch;
- mode: bit 2 of nibble 4;
- no channel, humidity, or trend.

The separate TCM97 branch remains explicitly testable. It uses the original packed 10-bit temperature conversion, negative marker `nibble 2 & 3 == 3`, battery bit 2 of nibble 2, and mode bit 0 of nibble 5. Home Assistant has no FHEM model override, so unknown 24-bit frames deterministically use ABS700 first.

### 25–32-bit messages

Messages are padded to 32 data bits. Model selection follows original branch order:

1. Validate the Mebus CRC before accepting Mebus.
2. If CRC validation or Mebus value validation fails, continue to the AURIOL branch.
3. Reject values outside the source temperature range of -30 C through 60 C.

Mebus behavior:

- CRC nibble 0 equals `(sum(nibbles[1:7]) - 1) & 0xF`;
- ID is nibbles 1–2;
- temperature is nibbles 3–5 masked to 10 bits;
- `nibble 3 & 0xC == 0xC` selects the original 10-bit negative conversion;
- channel is `(nibble 6 & 0xC) >> 2`;
- battery is `(nibble 6 & 0x2) >> 1`;
- manual mode is `nibble 6 & 0x1`;
- humidity and trend are absent.

AURIOL behavior:

- ID is the first byte;
- temperature is nibbles 3–5 masked to 11 bits, with the source negative conversion;
- battery is bit 3 of nibble 2;
- manual mode is bit 2 of nibble 2;
- channel is 0;
- trend is derived from the low two bits of nibble 7;
- humidity is absent.

## Live capture correction

The original 28-bit capture pads to `99B03D60`:

- model: Mebus;
- ID: `9B`;
- temperature: 6.1 C;
- channel: 1;
- battery: OK;
- mode: automatic.

The later capture with different leading bits pads to `39B05560`. Its Mebus CRC is valid:

```text
(9 + 11 + 0 + 5 + 5 + 6 - 1) & 15 = 3
```

It therefore remains model Mebus, ID `9B`, with temperature 8.5 C. It must not be relabeled AURIOL. A CRC-invalid frame uses the AURIOL fallback and can produce an identity such as `P0.1#AURIOL:5A`.

## Reading contract

`Weather0_1Reading` exposes:

- `model`;
- `sensor_id`;
- `channel` or `None`;
- `temperature`;
- `humidity`, always `None` for protocol 0.1;
- `battery_ok`;
- `manual_mode` or `None`;
- `trend` or `None`.

The entity layer creates temperature and battery entities. It does not create a humidity entity for Weather 0.1. Model-specific optional attributes are emitted only when present.

## Stable identity

Canonical addresses have the form:

```text
P0.1#<model>:<ID>
```

Examples include `P0.1#Mebus:9B`, `P0.1#ABS700:8F`, and `P0.1#AURIOL:5A`.

Temperature, humidity, battery, mode, trend, channel, and raw command are excluded. Model is included to avoid merging equal numeric IDs from different wire formats. `DecodedFrame.bits` and `command` retain the original demodulated bits.

This changes prior address keys. The repository's current-schema policy does not normalize old approvals; affected users must relearn and reapprove Weather 0.1 sensors.

## Implemented changes

- Repaired the incomplete `weather0_1.py` module and missing dataclass/CRC behavior.
- Added ABS700, explicit TCM97, Mebus, and AURIOL payload branches.
- Added deterministic right-padding and exact CUL framing interpretation.
- Added model-aware CRC-valid identity generation.
- Changed protocol 0.1 to automatic clock resolution and sync factor 26.
- Removed the invalid assumption that protocol 0.1 supplies humidity.
- Kept Weather 0.4 behavior independent.
- Updated learning, receiver, lifecycle, entity, and timing regressions.
- Corrected test expectations for Mebus channel 1 and model-aware addresses.

## Test matrix

The focused tests cover:

- both existing live `MS` captures;
- 24-bit ABS700;
- explicit TCM97;
- CRC-valid Mebus;
- CRC-invalid AURIOL fallback;
- positive and negative payload values;
- 24–32-bit generic demodulation;
- unknown pulse-pattern rejection;
- stable identity across changing measurements/status;
- distinct identities for different model IDs;
- RFFHEM registry timing;
- restart/reload payload reconstruction;
- learning, approval, dispatch, entity updates, and removal.

## Remaining hardening

Before calling the takeover release-complete:

1. Add exact RFFHEM Data.pm captures as named fixture vectors if they differ from the two existing captures.
2. Add explicit table-driven boundary vectors for -30 C and 60 C plus invalid neighbors.
3. Add a one-bit Mebus CRC corruption test and assert AURIOL fallback behavior.
4. Verify 25/26/27-bit right-padding with valid payloads, not only generic demodulation.
5. Recheck overlap and decoder priority with Weather 0.4 near-miss captures.
6. Decide whether generic `padding_bits` should be corrected for all protocols in a separate milestone.
7. Record the required relearning step in user-facing release notes.
8. Run the complete Python suite, `compileall`, and `git diff --check` after all documentation and test edits.

## Validation criteria

The implementation is acceptable when:

- imports and focused tests are clean;
- registry timing matches RFFHEM;
- raw lengths and right-padding match the source;
- Mebus CRC is mandatory;
- all reachable 24-bit and 32-bit model branches are tested;
- no protocol 0.1 humidity entity is created;
- device identity remains stable across mutable readings;
- learning, reload, dispatch, and removal agree on the canonical key;
- the complete suite passes;
- the identity migration and relearning requirement are documented.

## Non-goals

- No protocol-specific receive branches in `event.py` or `receiver.py`.
- No RFFHEM payload semantics in ESPHome C++.
- No `MU` or `MC` reception in this milestone.
- No unrelated Weather 0.2, 0.3, 0.4, or 7.1 behavior in the 0.1 decoder.
- No automatic legacy key migration.
