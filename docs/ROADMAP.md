# Roadmap

This roadmap summarizes the current implementation status and the order of remaining work. [REFACTORING_PLAN.md](REFACTORING_PLAN.md) is the authoritative detailed plan; update both documents together when phase status changes.

## Current position

The integration has completed the core refactoring work:

- typed configuration, runtime, and migration models;
- a shared Python message parser and explicit ESPHome event metadata;
- a protocol registry and generic pulse demodulation engine;
- migration of the existing ITv1, FreeTec 32.1, Protocol 41, Weather 0.1, and Weather 0.4 decoders;
- a receiver pipeline separated from protocol-specific payload and entity logic;
- gateway-scoped learning, diagnostics, deduplication, and sender devices;
- Home Assistant gateway service devices and platform-specific entity modules;
- 433.92 MHz and 868.35 MHz ESPHome examples;
- isolated multi-gateway behavior and optional future cross-gateway-correlation design.

The current Python baseline is **105 passing tests**. The ESPHome 433 and 868 example configurations have been validated successfully; the documented firmware compile path remains dependent on the available local toolchain and temporary secrets.

## Phase summary

| Phase | Status | Result |
| --- | --- | --- |
| 0 — Baseline | Done | Live regressions, current schemas, and legacy behavior inventoried. |
| 1 — Models, runtime, migration | Done | Typed models, `runtime_data`, options v2, and scoped device identity. |
| 2 — Parser and ESPHome boundary | Implementation complete; C++ fixture runner pending | Shared parser, event metadata, typed errors, serial fixtures, and refactored C++ formatter. |
| 3 — Registry and engine | Done | Declarative registry, generic demodulation, priorities, and ambiguity output. |
| 4 — Existing protocols | Done | All five existing protocol families use the registry and generic engine. |
| 5 — Receive, learn, device processing | Implementation complete | Protocol-neutral orchestration, learning state, deduplication, payload dispatch, and independent tests. |
| 6 — Home Assistant adaptation | Done | Service gateway, separated entities, scoped devices, diagnostics, translations, and robust reload behavior. |
| 7 — Multi-gateway and 868 MHz | Done | Frequency/capability data, 433/868 wrappers, isolated state, and future-correlation design. |
| 8 — Documentation and maintainability | In progress | English technical documentation is mostly complete; user documentation and plan synchronization remain. |
| 9 — Final review | Not started | Structured findings, confirmed work plan, fixes, and release decision remain. |

The detailed phase checklist in `REFACTORING_PLAN.md` remains authoritative where historical status details differ from this summary.

## Immediate milestones

### 1. Complete Phase 8 documentation

Remaining work:

- rewrite `README.md` as concise end-user documentation in English;
- verify `docs/DEVELOPMENT.md` remains the primary AI/contributor entry point and align it with the completed document set;
- verify that `README.md` and all files under `docs/` use English as their source language;
- keep `ROADMAP.md` and `REFACTORING_PLAN.md` synchronized;
- review cross-document links, terminology, and current test commands.

### 2. Verify documentation consistency

Before Phase 9 starts:

- verify all user and technical guidance in `README.md` and the English documents under `docs/` is current;
- retain the historical refactoring plan as the authoritative detailed status record while treating its remaining German prose as a documented translation backlog;
- keep the optional host C++ fixture-runner work and other implemented limitations explicit;
- rerun local Markdown link and terminology checks.

### 3. Start Phase 9 only after Phase 8

The final review must be conducted as an ordered process:

1. inspect architecture, data flow, compatibility, migrations, runtime, and ESPHome as one system;
2. record all findings in `docs/FINAL_REVIEW.md` before fixing them;
3. prioritize and confirm the remediation plan;
4. fix each confirmed finding independently with regression coverage;
5. run final Python and available ESPHome validation;
6. record accepted or deferred risks and the release decision.

No final-review finding should be fixed during the initial collection phase.

## Explicitly deferred work

These items are not part of the completed core refactor unless separately scheduled and accepted.

### Shared C++ fixture runner

The shared JSON fixtures are consumed by Python tests, but there is no host-side C++ executable that executes the same file against the formatter. This is a testing improvement, not a current parser or runtime feature.

Before implementing it:

- define a portable C++ test target;
- expose or adapt formatter helpers for host execution;
- avoid coupling the runner to a full ESPHome build;
- compare exact serialized output with the shared fixture contract;
- integrate invocation into development and CI instructions.

### Cross-gateway deduplication

Per-gateway deduplication is complete. Automatic correlation across two source IDs is deliberately disabled.

A future opt-in design must preserve independent gateway diagnostics and device identities, use bounded monotonic timing, include protocol and payload-aware fingerprints, and keep ambiguous or unauthenticated matches separate. See [MULTI_GATEWAY.md](MULTI_GATEWAY.md).

### Transmission support

ESPHome exposes a radio transmitter, and gateway capabilities persist `gateway_can_transmit`, but Home Assistant has no protocol encoder or transmit command path yet.

A future TX milestone requires:

- protocol-specific encoding rather than generic device toggles;
- an authenticated Home Assistant service path;
- gateway capability checks and routing by `source_id`;
- tests for round trips or known serialized pulses;
- explicit handling of RX/TX radio switching and failures.

### Additional message formats

`MU` and `MC` are typed and parsed, but the active receiver accepts `MS` only. Enabling either requires concrete wire semantics, protocol/engine support, fixtures, and error/dispatch tests.

### Arbitrary protocol entity generation

Payload interpretation is registry-driven, but Home Assistant entity setup is still explicit for current supported sensor categories. A future generic entity system needs a stable protocol payload schema, units, device classes, state classes, and migration strategy; it must not infer entity types from arbitrary decoder objects.

## Quality targets for future work

All new milestones should preserve these rules:

- one config entry per gateway;
- `source_id` before payload parsing as the primary routing boundary;
- no protocol-specific receive branches in `event.py`;
- stable device identity excludes mutable values;
- protocol 0 remains opt-in;
- unknown senders are collected only during active learning;
- user approval remains necessary before entity creation;
- RF payloads are not treated as authenticated identity;
- every behavior change has positive and negative regression coverage;
- every schema or identity change is migration-safe;
- sensitive raw bits, addresses, commands, and gateway identifiers remain redacted from diagnostics as required.

## Status update rule

When a milestone changes:

1. update `REFACTORING_PLAN.md` with the detailed tested state;
2. update the corresponding roadmap phase or deferred item;
3. update the relevant architecture, protocol, ESPHome, multi-gateway, or testing document;
4. run the complete Python suite and applicable ESPHome validation;
5. do not mark work complete based only on code presence; verify acceptance criteria and known limitations.
