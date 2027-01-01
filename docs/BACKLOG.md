# Long-term Backlog

This document contains open work that is not a short-term implementation task. Completed work belongs in the changelog or review archive. Current validation status belongs in [DEVELOPMENT.md](DEVELOPMENT.md); architecture boundaries belong in [ARCHITECTURE.md](ARCHITECTURE.md).

## Prioritization

Items are ranked in this order:

| Priority | Meaning |
| --- | --- |
| P0 | Release quality, security, privacy, or architecture risk that should be addressed next |
| P1 | High-value reliability or maintainability improvement |
| P2 | Useful capability after P0/P1 dependencies are stable |
| P3 | Feature or evidence item with external hardware, product decisions, or substantial new design |

Use an item’s acceptance criteria to create a focused issue or milestone. Do not mark it complete until the implementation, tests, and documentation are validated.

## Hardware and protocol evidence

### Obtain remaining protocol-205 evidence

- **Priority:** P3
- **Goal:** validate a real eight-byte WH25A packet and independently confirm battery polarity.
- **Why:** seven-byte live captures are covered, but the eight-byte variant and battery interpretation remain external evidence gaps.
- **Acceptance:** preserve the live capture, compare it with an independent reference, add regression coverage, and update [PROTOCOLS.md](PROTOCOLS.md) with the conclusion.

### Decide RF-strength placement

- **Priority:** P2
- **Goal:** decide whether reception strength belongs on the gateway, sender device, or both.
- **Why:** current RF quality is a structural estimate, not authenticated sender RSSI.
- **Acceptance:** define supported message metadata, stale-value behavior, device ownership, privacy rules, translations, and lifecycle tests before implementation.

## Validation and release quality

### Add automated CI

- **Priority:** P0
- **Goal:** run the supported Python, translation, static, and ESPHome validation automatically.
- **Status:** Partially implemented; Python/static checks and both ESPHome `config` commands run in GitHub Actions. Full firmware builds and hardware-only checks remain explicit.
- **Acceptance:** extend CI as toolchain cost permits, while clearly reporting skipped hardware-only checks.

### Add a shared C++ fixture runner

- **Priority:** P1
- **Depends on:** automated CI
- **Goal:** execute `signalduino_messages.json` against the actual C++ `MS` formatter.
- **Acceptance:** a portable host or toolchain target compares exact serialized output without requiring a full firmware build and is invoked by documented automation.

### Add real Home Assistant acceptance coverage

- **Priority:** P1
- **Depends on:** automated CI
- **Goal:** validate manifest dependencies, config flow, entity lifecycle, native ESPHome events, and UI states outside the local stub harness.
- **Acceptance:** at least one maintained smoke-test path runs against a supported Home Assistant installation and records its limitations.

## Gateway features

### Correlate receptions across gateways

- **Priority:** P3
- **Goal:** optionally suppress one transmission received by multiple gateways without merging gateway identities.
- **Acceptance:** user opt-in, bounded monotonic timing, protocol/payload-aware fingerprints, preserved per-gateway diagnostics, ambiguity handling, and disablement without data loss.

### Add transmission support

- **Priority:** P2
- **Goal:** expose authenticated, protocol-specific Home Assistant transmission through capable gateways.
- **Acceptance:** protocol encoders, gateway capability/routing checks, RX/TX switching, explicit failures, and round-trip or known-pulse tests.

### Use one canonical gateway frequency

- **Priority:** P1
- **Goal:** derive CC1101 radio configuration and numeric Home Assistant metadata from one ESPHome value.
- **Acceptance:** both 433.92 MHz and 868.35 MHz examples validate and tests prove the radio frequency matches emitted event metadata.

### Discover unconfigured ESPHome gateways

- **Priority:** P2
- **Goal:** detect unknown `source_id` events and prefill a user-confirmed config flow.
- **Acceptance:** global listener, deduplicated notifications, capability metadata, explicit confirmation, existing-entry exclusion, and multi-gateway lifecycle tests.

## Protocol and entity extensibility

### Support additional message formats

- **Priority:** P3
- **Depends on:** trusted captures and concrete upstream wire contracts
- **Goal:** define concrete reception and decoder behavior for `MU` and `MC`.
- **Acceptance:** documented wire contracts, typed fields, captures, decoder semantics, and positive/negative routing tests before runtime enablement.

### Define generic payload entity descriptions

- **Priority:** P0
- **Goal:** let registered payload protocols describe supported entities without hard-coded branches in the sensor platform.
- **Acceptance:** stable schemas for values, units, device/state classes, optional attributes, availability, migration, and entity naming.

## Backlog rules

- Keep only open long-term work here.
- Move completed items to `CHANGELOG.md` or an archived review.
- Keep short-term bugs and implementation tasks in issues.
- Add dependencies and measurable acceptance criteria before prioritization.
- Remove an item only when completion has evidence, not merely code presence.
