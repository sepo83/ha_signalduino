# Testing Guide

This document describes the validation layers for **HA SignalDuino** (`ha_signalduino`), how to run them, and what to test when changing each part of the integration.

## Test philosophy

Keep each change set runnable and preserve known live captures. Changes should be covered by the narrowest useful test first and then validated with the complete suite.

For protocol changes, test the data path separately:

1. serial parsing;
2. declarative demodulation;
3. stable device identity;
4. payload interpretation;
5. learning and approval;
6. event or sensor dispatch;
7. current-schema persistence, reload, and removal where affected.

A protocol must not be considered tested merely because the registry contains a definition or the parser accepts a string.

## Python test suite

Run from the integration root:

```sh
python -m unittest discover -s tests -t . -p 'test_*.py'
```

Run one test module:

```sh
python -m unittest tests.test_message
```

Run one specific test:

```sh
python -m unittest tests.test_message.MessageParserTests.test_shared_esphome_message_fixtures
```

The suite uses standard-library `unittest` and a small package bootstrap in `tests/__init__.py`. Production modules use package-relative imports only, so tests import integration modules through the same relative-import graph used at runtime without requiring a Home Assistant installation.

### Test coverage map

| Test module | Primary responsibility |
| --- | --- |
| `test_message.py` | `MS`/`MU`/`MC`/`MN` parsing, strict errors, event metadata, and shared ESPHome fixtures. |
| `test_protocol_engine.py` | Clock/tolerance matching, declarative demodulation, registry order, and ambiguity resolution. |
| `test_itv1.py` | Registry-backed ITv1/PT2262/EV1527 decoding, overflow captures, repeated frames, and rejection cases. |
| `test_protocol_fallback.py` | Optional protocol-0 generic fallback captures and sync-free fallback behavior. |
| `test_protocol_32_1.py` | FreeTec protocol 32.1 reference decoding and generic-capture rejection. |
| `test_protocol_41.py` | Protocol 41 decoding, overflow rejection, and length validation. |
| `test_weather0_1_engine.py` | Weather 0.1 frame decoding, lengths, rejection, and stable identity hooks. |
| `test_weather0_1.py` | Weather 0.1 live capture and payload interpretation. |
| `test_weather0_4_engine.py` | Weather 0.4 frame decoding, lengths, deduplication, and stable identity hooks. |
| `test_weather0_4.py` | Weather 0.4 payload decoding, reference behavior, lengths, and negative values. |
| `test_weather_wh65.py` | Protocol-204 `MN` capture, CRC, stable identity, 16/17-byte forms, FIFO padding, and payload interpretation. |
| `test_receiver.py` | Gateway routing, frequency behavior, deduplication, registry decoding, and payload/event dispatch. |
| `test_learning.py` | Learning windows, candidate handling, approvals, reload signatures, diagnostics, and scoped devices. |
| `test_overflow_learning.py` | Generic fallback behavior for an overflowed live capture. |
| `test_models.py` | Gateway, message, frame, candidate, approved-device, and runtime models. |
| `test_migrations.py` | Current options-schema acceptance and deterministic rejection of legacy or incomplete data. |
| `test_translations.py` | Source/translation structure, placeholders, and entity translation keys. |
| `test_lifecycle.py` | Executable Home Assistant-style entity lifecycle, platform setup/unload, options approval/rejection, and device-registry removal using a local minimal harness. |

## Shared message fixtures

`tests/fixtures/signalduino_messages.json` is the serialized contract between the ESPHome `MS` formatter and the Python parser. Each fixture supplies a serialized message and expected typed fields.

Its top-level `version` mirrors the integration's `SIGNALDUINO_CONTRACT_VERSION`. Tests also verify that the 433 MHz and 868 MHz YAML examples emit the same value through `signalduino_contract_version`.

`MS` fixtures additionally carry `CV`, which is linked to the C++ and Python `SIGNALDUINO_MS_COMPONENT_VERSION` constants. This separates copied-YAML compatibility from compiled serializer compatibility.

Current cases cover:

- repeated ITv1 sync framing;
- `SP=-1`;
- overflow;
- RSSI;
- unknown metadata.

When changing `signalduino_ms.cpp`, `message.py`, or the event envelope:

1. update or add a fixture;
2. verify exact pattern durations and indices;
3. run `test_message.py`;
4. run ESPHome config/build validation;
5. compare C++ and Python results manually until a shared C++ host test runner exists.

The current environment has no host-side C++ fixture runner, so fixture execution is performed directly only by Python tests.

## Protocol test requirements

Every new or migrated protocol must include positive and negative tests.

### Required positive evidence

- An `MS` or byte-aligned `MN` capture decodes to the expected bits.
- The registered protocol produces the expected `protocol_id` and encoding.
- Stable address and changing command are separated correctly.
- Supported frame lengths and repeated frames behave as documented.
- Payload values are independently verified where applicable.
- The same stable sender identity remains unchanged when measurements or commands change.

### Required negative evidence

- Incorrect clock is rejected for pulse-pair protocols.
- Missing, invalid, or mismatched sync is rejected or handled as documented; for packet/FIFO `MN` protocols, sync is validated by the radio before the Python event arrives.
- Unknown pattern pairs are rejected for `MS`; malformed hexadecimal data is rejected for `MN`.
- Frames below and above permitted lengths are rejected.
- Overflow is rejected when the protocol declares it unacceptable.
- Nearby definitions do not unexpectedly claim the same capture unless ambiguity is intentional and tested. For `MN`, overlap checks must compare capture decoders.

### Test isolation

Prefer pure unit tests around `demodulate_protocol`, `decode_protocol_frames`, identity hooks, and payload hooks. Use orchestration tests separately for whitelist, learning, approval, dispatch, and runtime listeners.

Do not add protocol-specific checks to `event.py` merely to make a test pass. If production needs registry behavior, test the registry and generic engine instead.

## Live capture policy

Preserve original captures when possible. Do not normalize a live message silently before storing it in a regression test, because serialization order, repeated frames, overflow, and pattern indices can expose real compatibility issues.

For each capture, document or assert:

- source protocol;
- original serialized message;
- expected bits;
- expected encoding and stable address;
- expected command or payload;
- whether overflow is expected;
- why unknown or generic fallback behavior is valid.

Avoid embedding personal sender addresses or user-specific approvals in production defaults. Example captures in tests and documentation are acceptable, but they must not become default allowlisted devices.

## Learning and persistence tests

Changes to options or device state should verify:

- unknown frames are ignored outside learning;
- valid frames become candidates only during an active learning window;
- pending candidates do not create sender entities;
- existing approvals are recognized through their current canonical keys only;
- approval, rejection, deletion, and re-learning preserve expected current state;
- complete version-4 options are accepted with all user names, roles, areas, and addresses intact;
- complete 0.3.x version-2 options migrate to version 4;
- the former complete 0.3 default whitelist gains protocol 125 while customized whitelists remain unchanged;
- complete 0.4.x version-3 options migrate to version 4;
- the former complete 0.4 default whitelist gains protocol 205 while customized whitelists remain unchanged;
- unsupported schema versions, missing option maps, wrong value types, and incomplete device records are rejected without normalization;
- candidate-only option updates do not reload platforms unnecessarily;
- approval, whitelist, or learning-duration changes do affect reload behavior as designed.

## Multi-gateway tests

Every gateway-sensitive change should verify:

- events are ignored before parsing when `source_id` differs;
- runtime state is not shared between config entries;
- the same sender address on different gateways has different device identifiers;
- a verified ESPHome event links the gateway service device through `via_device_id` once;
- missing or non-ESPHome device IDs preserve the unlinked fallback;
- deduplication is gateway- and message-type-scoped;
- legacy unversioned ESPHome events remain accepted and are diagnosed as compatible;
- current contract events remain accepted;
- malformed or unsupported future contract versions are rejected before protocol decoding;
- unsupported `MS` component versions are rejected independently of the envelope contract;
- incompatible contract status is exposed without parsing sensitive payload fields into diagnostics;
- 433.92 MHz and 868.35 MHz gateways expose and decode only their compatible protocols;
- new config-entry defaults contain only protocols for the selected frequency;
- a frequency mismatch is diagnosed without silently accepting the wrong routing identity;
- deletion by one gateway cannot remove a same-address sender owned by another gateway.

Cross-gateway deduplication is intentionally not active. Do not add a test expecting automatic merging unless that future feature has its own explicit design and opt-in configuration.

## ESPHome validation

The ESPHome YAML uses local secrets. Before `config` or `compile`, create an ignored `esphome/secrets.yaml` with test-only values:

```yaml
wifi_ssid: "test-wifi"
wifi_password: "test-password"
rf_gateway_433_api_encryption_key: "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="
rf_gateway_868_api_encryption_key: "AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI="
```

Validate both gateway examples:

```sh
esphome config esphome/signalduino_rx_433.yaml
esphome config esphome/signalduino_rx_868.yaml
```

Build both firmware variants when C++ or base YAML changed:

```sh
esphome compile esphome/signalduino_rx_433.yaml
esphome compile esphome/signalduino_rx_868.yaml
```

Always remove temporary test secrets after validation:

```sh
rm esphome/secrets.yaml
```

Never commit credentials or generated secret files.

## Translation validation

Changes to `strings.json`, `translations/en.json`, `translations/de.json`, or entity translation keys must run `test_translations.py` and the full suite.

The tests verify:

- matching source and translation structure;
- matching description placeholders;
- entity translation keys used by runtime code;
- consistency across English and German files.

## Diagnostics and redaction tests

Test parsed diagnostics as typed models and dictionary output. Validate:

- sync, overflow, patterns, pulse count, and quality basis;
- protocol status and last error;
- frequency mismatch behavior;
- redaction of source ID, names, addresses, commands, and raw bits in exact dictionary fields.

Treat `hass` diagnostics as potentially logged or exported. A new dynamic map key that contains a sensitive identifier should be reviewed carefully; exact-name recursive redaction does not necessarily redact arbitrary map keys.

## Recommended change matrix

| Change | Minimum validation |
| --- | --- |
| Parser or message field | `test_message.py`, shared fixtures, all Python tests, ESPHome config. |
| `signalduino_ms.cpp` or shared YAML | shared fixture review, both ESPHome configs, compile if available, all Python tests. |
| `ProtocolSpec` or protocol hook | protocol-specific tests, engine tests, receiver tests, full Python suite. |
| Learning/approval options | learning, current-schema validation, models, translations, full Python suite. |
| Device identity or removal | learning, scoped identity, reload, current-schema validation, full Python suite. |
| Diagnostics/redaction | learning/receiver tests and representative diagnostics review. |
| Entity or translation key | lifecycle tests, translation tests, relevant setup/dispatch tests, full Python suite. |
| Config entry or persistence schema | current-schema validation, models, routing, full Python suite. |

## Pre-commit checklist

1. Read `docs/DEVELOPMENT.md`, `docs/ARCHITECTURE.md`, and `docs/ROADMAP.md` for the active scope and constraints.
2. Keep the implementation and protocol ownership boundaries intact.
3. Add a regression test before or with the fix.
4. Run the narrow affected test module.
5. Run the complete Python suite.
6. Run both ESPHome config validations for ESPHome changes.
7. Build firmware for C++ changes when the toolchain is available.
8. Run `git diff --check`.
9. Confirm no secrets or generated build files are present in the diff.
10. Update the affected technical documentation and roadmap when behavior or milestone status changed.

## Known validation limits

- No host-side C++ test executable directly consumes `signalduino_messages.json`.
- The integration test suite now executes platform setup/unload, entity add/remove, options-flow approval/rejection, and device-registry removal against a minimal Home Assistant API harness. It remains independent of a full Home Assistant installation.
- Full Home Assistant runtime UI behavior, live ESPHome API delivery, and real hardware timing still require manual commissioning.
- ESPHome compile availability depends on the local toolchain and cached platform dependencies.

A successful unit suite is necessary but is not a substitute for validating a changed radio formatter against real hardware captures.
