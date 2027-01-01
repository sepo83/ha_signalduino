# Development Guide

This is the primary developer entry point for contributors and AI coding agents. Start here for current architecture, workflow, and validation rules.

## Read these first

1. [ARCHITECTURE.md](ARCHITECTURE.md) — runtime boundaries and end-to-end data flow.
2. [BACKLOG.md](BACKLOG.md) — open long-term work and prioritization candidates.
3. [TESTING.md](TESTING.md) — required validation by change type.
4. [FINAL_REVIEW.md](archive/FINAL_REVIEW.md) — archived release findings and final acceptance evidence.

Use the specialized documents when changing a specific area:

- [ESPHOME.md](ESPHOME.md) for the CC1101 and firmware boundary.
- [MESSAGE_FORMATS.md](MESSAGE_FORMATS.md) for `MS`, `MU`, `MC`, and event metadata.
- [PROTOCOLS.md](PROTOCOLS.md) for registry definitions and new decoder work.
- [PROTOCOL_MATRIX.md](PROTOCOL_MATRIX.md) for upstream and local protocol support status.
- [MULTI_GATEWAY.md](MULTI_GATEWAY.md) for source IDs, frequency behavior, and isolation.

## Work rules

- Track active short-term work in issues; use the backlog only for open long-term work.
- Keep every intermediate change runnable, and validate persistence changes explicitly against the current schema.
- Do not mark a milestone complete based only on code presence; verify its acceptance criteria and tests.
- Update specialized documentation when status or scope changes; update the backlog only for open long-term work.
- Keep all new developer and user documentation in English.
- Do not put protocol-specific decoding or payload branches in `event.py`.
- Keep ESPHome protocol-neutral; protocol selection, payload decoding, approval, and entities belong to Home Assistant.
- Keep sender identity stable. Mutable commands and measurement values must not be device identity.
- Preserve per-gateway isolation through `source_id`.
- Use package-relative imports in production and entity modules; do not add top-level import fallbacks for tests.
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

1. preserve a real or reference `MS` or `MN` capture;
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
python -m unittest discover -s tests -t . -p 'test_*.py'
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

The GitHub Actions workflow runs the complete Python suite, syntax compilation, whitespace validation, and both ESPHome configuration checks. ESPHome is pinned to `2026.12.3` in CI.

## ESPHome validation requires temporary secrets

> **AI/test instruction:** Before running any ESPHome `config` or `compile` command, create `esphome/secrets.yaml` with test-only values. The file is intentionally ignored by Git and must not be committed.

The checked-in 433 MHz and 868 MHz examples resolve these keys:

```yaml
wifi_ssid: "test-wifi"
wifi_password: "test-password"
rf_gateway_433_api_encryption_key: "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="
rf_gateway_868_api_encryption_key: "AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI="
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
- an explicit compatibility decision for `SIGNALDUINO_CONTRACT_VERSION` and its supported version range;
- an explicit serializer decision for `SIGNALDUINO_MS_COMPONENT_VERSION` when C++ `MS` output changes;
- old unversioned firmware coverage when event metadata changes;
- parser tests for valid and invalid fields;
- consistency tests for `message_type` and the raw prefix;
- routing tests for `source_id` and frequency metadata;
- both ESPHome configuration validations;
- firmware compilation when the toolchain is available.

`MU` and `MC` are modelled but not active reception formats. Enabling one requires a documented wire contract and decoder behavior, not parser support alone.

## Persistence and current-schema boundary

The integration is treated as a fresh installation from the refactored schema onward. Current config entries use version 4 and complete options schema 4. `async_migrate_entry` narrowly upgrades complete version-2 entries from 0.3.x and version-3 entries from 0.4.x, adding newly default-enabled protocols only to exact former default whitelists while preserving customized lists. Other legacy structures remain unsupported. A schema change must update the validator, config flow, migration boundary, and regression tests together.

Device registry identifiers and sender keys use the current gateway-scoped canonical format only. Device options must contain the complete required fields for pending and approved devices. Do not reintroduce fallback key matching, partial-device normalization, or legacy registry migration without a separately approved migration milestone.

Document this boundary when changing setup, persistence, device identity, or removal behavior. User-facing instructions must direct unsupported installations to recreate the config entry and relearn approved senders rather than imply automatic migration.

## Diagnostics and privacy

RF diagnostics may be exported for support, so do not expose stable sender identifiers unnecessarily. Review exact field names and dynamic map keys when adding data. Raw bits, commands, addresses, names, and source IDs must remain redacted where required.

Quality is an ESPHome/pulse-structure estimate, not authenticated RSSI or transmitter identity.

## Documentation workflow

When behavior, architecture, protocol boundaries, or test commands change:

1. update the implementation;
2. add or update regression coverage;
3. validate the affected and complete suites;
4. update the specialized document;
5. update `BACKLOG.md` only if long-term scope changed;
6. keep `README.md` user-focused rather than duplicating internal details.

Review findings must be collected in a new review record; the archived [`FINAL_REVIEW.md`](archive/FINAL_REVIEW.md) is historical evidence and must not be overwritten for unrelated future work.

## Review workflows

Choose the review scope explicitly before inspecting code. Every review must record its baseline, changed scope, findings, validation, and release or next-step decision.

### Full review

Use a full review for a release, major architecture change, security/privacy audit, or completed refactoring. Inspect the complete current workspace across Python, ESPHome C++/YAML, migrations, persistence, config flow, learning, receiver, registry/engine, entities, diagnostics, tests, and documentation.

The review baseline is the current checked-out revision plus any intentionally included working-tree changes. Collect all findings before remediation and validate the full system after fixes.

### Delta review

Use a delta review for normal development, a pull request, or one refactoring phase. Select one reproducible baseline:

- a commit: `git diff <commit>...HEAD`;
- a tag: `git diff <tag>...HEAD`;
- a merge base: `git diff $(git merge-base <target-branch> HEAD)...HEAD`;
- the uncommitted workspace: `git diff HEAD` and `git diff --cached`.

Review the changed files plus directly affected callers, imports, tests, schemas, translations, and documentation. A date alone is insufficient as a primary baseline; resolve it to a commit or tag and record that revision in the review result.

For a delta review, verify:

1. whether behavior changed intentionally;
2. regression, security, privacy, migration, concurrency, and lifecycle impact;
3. positive and negative tests for each behavior change;
4. documentation and backlog updates for long-term scope or boundary changes;
5. unrelated or accidental edits;
6. the narrow test suite and the complete Python suite.

### Specialized review scopes

- **Working-tree review:** inspect staged and unstaged changes before committing.
- **Phase review:** compare the phase against its acceptance criteria and inspect only the phase delta plus affected dependencies.
- **Finding verification review:** verify one prior finding's reproduction, fix, regression, and resolved status independently.
- **Release review:** combine a full review of the release candidate with a delta review since the last accepted tag or release commit.

Prefer a delta review for routine work and a full review at final acceptance. When a phase contains broad cleanup across schemas, module ownership, or imports, follow it with a separate release or full-system review rather than treating a clean diff as sufficient evidence.

## Current validation status

The current Python baseline is 210 passing tests and includes verified ESPHome-to-gateway `via_device_id` linking after the Fine Offset WH24/WH65 protocol-204 implementation, protocol-matrix drift coverage, stable WH31 protocol-125 decoder and lifecycle coverage, 0.3/0.4 migration regressions, live protocol-205 decoder/entity coverage, preserved seven/eight-byte 205 fixtures, Ralf9 FreeTec 32.1 precedence regressions, user-facing **HA SignalDuino** branding coverage, gateway-frequency protocol filtering, and ESPHome event/C++ component-contract version coverage. The 433.92 MHz and 868.35 MHz ESPHome configurations have both passed `esphome config` validation with temporary secrets, and the 433.92 MHz firmware has passed a full `esphome compile` with the `CV` serializer marker. The 868.35 MHz firmware has also passed a full `esphome compile`. WH31 and protocol 205 are enabled by default after live hardware validation. Protocol 205 battery polarity and a live eight-byte WH25A capture remain external evidence points. Host C++ fixture-runner limitations must still be recorded separately.
