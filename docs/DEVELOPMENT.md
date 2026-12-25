# Development Guide

This is the primary developer entry point for contributors and AI coding agents. Start with this file, then read [REFACTORING_PLAN.md](REFACTORING_PLAN.md) before any multi-step implementation work.

## Read these first

1. [REFACTORING_PLAN.md](REFACTORING_PLAN.md) — authoritative phase order, completed work, acceptance criteria, and next tasks.
2. [ROADMAP.md](ROADMAP.md) — concise status summary and future milestones.
3. [ARCHITECTURE.md](ARCHITECTURE.md) — runtime boundaries and end-to-end data flow.
4. [TESTING.md](TESTING.md) — required validation by change type.

Use the specialized documents when changing a specific area:

- [ESPHOME.md](ESPHOME.md) for the CC1101 and firmware boundary.
- [MESSAGE_FORMATS.md](MESSAGE_FORMATS.md) for `MS`, `MU`, `MC`, and event metadata.
- [PROTOCOLS.md](PROTOCOLS.md) for registry definitions and new decoder work.
- [MULTI_GATEWAY.md](MULTI_GATEWAY.md) for source IDs, frequency behavior, and isolation.

## Work rules

- Continue phases in the order defined by the refactoring plan.
- Keep every intermediate change runnable and migration-safe.
- Do not mark a phase complete based only on code presence; verify its acceptance criteria and tests.
- Update the detailed plan and `ROADMAP.md` when status or scope changes.
- Keep all new developer and user documentation in English.
- Do not put protocol-specific decoding or payload branches in `event.py`.
- Keep ESPHome protocol-neutral; protocol selection, payload decoding, approval, and entities belong to Home Assistant.
- Keep sender identity stable. Mutable commands and measurement values must not be device identity.
- Preserve per-gateway isolation through `source_id`.
- Keep Protocol 0 opt-in and never use it as an implicit fallback for every decode failure.
- Do not commit secrets, generated firmware, caches, personal sender addresses as defaults, or user approvals.

## Core extension boundaries

| Change | Primary owner |
| --- | --- |
| Gateway model and lifecycle | `models.py`, `__init__.py`, `migrations.py` |
| Serial parsing and event metadata | `message.py`, `errors.py` |
| Protocol definition | `protocol_model.py`, `protocols.py` |
| Pulse demodulation | `protocol_engine.py` |
| Routing and reception dispatch | `receiver.py` |
| Learning and pending/approved state | `learning.py`, `device_options.py`, `config_flow.py` |
| Entity construction | `entities/`, thin platform setup modules |
| ESPHome pulse formatting | `esphome/components/signalduino_ms/` |

## Adding or changing a protocol

Follow [PROTOCOLS.md](PROTOCOLS.md). In short:

1. preserve a real or reference `MS` capture;
2. define a `ProtocolSpec` in the registry;
3. add a stable identity hook;
4. add payload, filter, or post-demodulation hooks only when necessary;
5. add positive and negative decoder tests;
6. verify learning, approval, and event/payload dispatch;
7. keep the protocol disabled by default until overlap and compatibility are demonstrated.

Do not move RFFHEM timing behavior into the ESPHome component. Do not add another independent decoder chain in `event.py`.

## Python validation

Run the complete Python test suite from the integration root:

```sh
python -m unittest discover -s tests -p 'test_*.py'
```

Run an affected module while iterating, then always run the complete suite:

```sh
python -m unittest tests.test_message
python -m unittest tests.test_protocol_engine
python -m unittest tests.test_receiver
```

Before considering work complete, run:

```sh
git diff --check
```

Review [TESTING.md](TESTING.md) for protocol, migration, entity, diagnostics, and multi-gateway change matrices.

## ESPHome validation requires temporary secrets

> **AI/test instruction:** Before running any ESPHome `config` or `compile` command, create `esphome/secrets.yaml` with test-only values. The file is intentionally ignored by Git and must not be committed.

The checked-in 433 MHz and 868 MHz examples resolve these keys:

```yaml
wifi_ssid: "test-wifi"
wifi_password: "test-password"
api_encryption_key: "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="
```

These values are only validation placeholders. Use real credentials only in a local, untracked `secrets.yaml`.

Validate both gateway examples from the integration root:

```sh
esphome config esphome/signalduino_rx_433.yaml
esphome config esphome/signalduino_rx_868.yaml
```

For a full firmware build:

```sh
esphome compile esphome/signalduino_rx_433.yaml
esphome compile esphome/signalduino_rx_868.yaml
```

After validation or compilation, remove the temporary secrets file if the environment created it:

```sh
rm esphome/secrets.yaml
```

Do not report `esphome config` as proof of a firmware build. Record each validation separately.

## Message contract changes

Any change to `signalduino_ms.cpp`, event metadata, `message.py`, or `SignalDuinoMessage` must include:

- updated shared fixtures in `tests/fixtures/signalduino_messages.json` when serialized output changed;
- parser tests for valid and invalid fields;
- consistency tests for `message_type` and the raw prefix;
- routing tests for `source_id` and frequency metadata;
- both ESPHome configuration validations;
- firmware compilation when the toolchain is available.

`MU` and `MC` are modelled but not active reception formats. Enabling one requires a documented wire contract and decoder behavior, not parser support alone.

## Persistence and migration

Options and config-entry schema changes require a migration and regression tests. Preserve valid user-provided names, roles, areas, protocol choices, candidates, and approved devices.

Device registry identifiers and sender keys are compatibility surfaces. Prefer additive normalization and accept supported legacy representations. Do not migrate a shared or ambiguous registry entry without evidence of exclusive ownership.

## Diagnostics and privacy

RF diagnostics may be exported for support, so do not expose stable sender identifiers unnecessarily. Review exact field names and dynamic map keys when adding data. Raw bits, commands, addresses, names, and source IDs must remain redacted where required.

Quality is an ESPHome/pulse-structure estimate, not authenticated RSSI or transmitter identity.

## Documentation workflow

When behavior, architecture, protocol boundaries, or test commands change:

1. update the implementation;
2. add or update regression coverage;
3. validate the affected and complete suites;
4. update the specialized document;
5. update `REFACTORING_PLAN.md` and `ROADMAP.md` if status or scope changed;
6. keep `README.md` user-focused rather than duplicating internal details.

Phase 9 is a distinct review workflow. Findings must first be collected and recorded in `docs/FINAL_REVIEW.md`; do not mix initial finding collection with untracked fixes.

## Current validation status

The current Python baseline is 120 passing tests. The 433.92 MHz and 868.35 MHz ESPHome configurations have both passed `esphome config` validation with temporary secrets. Firmware compile status and any host C++ fixture-runner limitations must be recorded explicitly rather than inferred from configuration validation.
