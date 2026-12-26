# Roadmap

This roadmap is the current status and future-work source of truth. Completed refactoring details and review evidence remain available in [`archive/FINAL_REVIEW.md`](archive/FINAL_REVIEW.md).

## Current position

The integration has completed the core refactoring work:

- typed configuration, runtime, and current-schema validation models;
- a shared Python message parser and explicit ESPHome event metadata;
- a protocol registry and generic pulse demodulation engine;
- migration of the existing ITv1, FreeTec 32.1, Protocol 41, Weather 0.1, and Weather 0.4 decoders;
- a receiver pipeline separated from protocol-specific payload and entity logic;
- gateway-scoped learning, diagnostics, deduplication, and sender devices;
- Home Assistant gateway service devices and platform-specific entity modules;
- 433.92 MHz and 868.35 MHz ESPHome examples;
- isolated multi-gateway behavior and optional future cross-gateway-correlation design.
- protocol hooks and payload decoders separated from the removed historical `itv1.py` collector.
- Fine Offset WH24 / WH65A/B protocol 204 with byte-aligned 868.35 MHz `MN` reception, CRC validation, stable identity, and nine weather entities.

The current Python baseline is **148 passing tests**.

## Phase summary

| Phase | Status | Result |
| --- | --- | --- |
| 0 — Baseline | Done | Live regressions, current schemas, and legacy behavior inventoried. |
| 1 — Models, runtime, migration | Done | Typed models, `runtime_data`, the original options-v2 milestone, and scoped device identity. Later Phase 11 cleanup replaced migration compatibility with current-schema validation. |
| 2 — Parser and ESPHome boundary | Implementation complete; C++ fixture runner pending | Shared parser, event metadata, typed errors, serial fixtures, and refactored C++ formatter. |
| 3 — Registry and engine | Done | Declarative registry, generic demodulation, priorities, and ambiguity output. |
| 4 — Existing protocols | Done | All five existing protocol families use the registry and generic engine. |
| 5 — Receive, learn, device processing | Implementation complete | Protocol-neutral orchestration, learning state, deduplication, payload dispatch, and independent tests. |
| 6 — Home Assistant adaptation | Done | Service gateway, separated entities, scoped devices, diagnostics, translations, and robust reload behavior. |
| 7 — Multi-gateway and 868 MHz | Done | Frequency/capability data, complete 433/868 examples, isolated state, and future-correlation design. |
| 8 — Documentation and maintainability | Done | English user and technical documentation is complete. |
| 9 — Final review | Done | All FR-001 through FR-011 findings are resolved; Python and both ESPHome configurations passed final validation. |
| 10 — Remove historical `itv1.py` collector | Done | Hooks, weather payloads, and protocol-0 fallback now use dedicated modules; legacy collector and frame confirmer are removed. |
| 11 — Legacy and import cleanup | Done | Dead constants, import fallbacks, runtime aliases, legacy persistence paths, and noncanonical identity handling are removed; documentation now states the fresh-install boundary. |
| 12 — Phase 10/11 delta review | Done | Reviewed baseline `2bb55c03e438021289037a62048ed96860945901`; FR-012 through FR-014 are resolved and 123 Python tests pass. |
| 13 — Weather 0.1 RFFHEM takeover | Implementation complete; release hardening pending | Exact 0.1 timing, CUL framing, model branches, Mebus CRC, model-aware identity, receiver/lifecycle coverage, and user-impacting relearning documentation. |
| 14 — Fine Offset WH24 / WH65 protocol 204 | Done | Hardware-validated 868.35 MHz CC1101 FIFO reception, `MN` capture hook, CRC/payload decoding, stable identity, nine weather entities, automated lifecycle coverage, a real 20-byte station capture, successful firmware compilation, and default enablement. |

The completed phase record and separately scheduled future milestones are maintained in this roadmap; `archive/FINAL_REVIEW.md` preserves the release audit trail.

## Immediate milestones

### Completed Phase 9 review

Final review evidence:

- 120 Python tests pass;
- 433.92 MHz and 868.35 MHz ESPHome configurations pass validation;
- all FR-001 through FR-011 findings are resolved;
- remaining bounded risks are documented in the final review and deferred-work sections.

### Release consistency

Verified at closure:

- all user and technical guidance in `README.md` and the English documents under `docs/` is current;
- the finalized architecture, schema boundary, and validation state are documented without relying on a separate phase plan;
- the optional host C++ fixture-runner work and other deferred limitations are explicit;
- local Markdown link and terminology checks are rerun.

### Final validation and acceptance

The final review must be conducted as an ordered process:

1. inspect architecture, data flow, compatibility, migrations, runtime, and ESPHome as one system — complete;
2. record all findings in a new review record; the archived [`archive/FINAL_REVIEW.md`](archive/FINAL_REVIEW.md) remains historical evidence — complete;
3. prioritize and confirm the remediation plan — complete;
4. fix each confirmed finding independently with regression coverage — complete;
5. run final Python and available ESPHome validation — complete;
6. record accepted or deferred risks and the release decision — complete.

Phase 9 is complete. Phase 10 removed the historical collector, and no runtime references to it remain. Phase 11 is complete: the code and documentation now target the current canonical schema without legacy persistence or registry compatibility. Phase 12 is complete: the bounded delta review resolved FR-012 through FR-014. Phase 14 implemented and hardware-validated protocol 204; it is now stable and enabled by default while frequency priority keeps 868.35 MHz gateways focused on their packet receiver. Further work proceeds only through separately scheduled milestones from the deferred list.

## Fresh-install persistence boundary

From Phase 10 onward, the supported deployment target is a fresh installation. Config entry version 2 and complete schema-versioned options are mandatory. Unsupported versions, incomplete pending or approved device records, old sender keys, and unscoped registry identifiers are not migrated. Users of an earlier persisted installation must recreate the entry and relearn/approve senders. No compatibility shim is retained for those installations.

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

### Single-source gateway frequency

ESPHome examples currently require both `signalduino_frequency` (for example `433.92MHz`) for CC1101 configuration and `signalduino_frequency_hz` (for example `433920000`) for Home Assistant event metadata. This avoids relying on ESPHome substitution arithmetic, but duplicates the frequency and permits mismatched example values.

A future improvement should accept one canonical frequency value and derive both the ESPHome radio value and numeric Hertz metadata from it. Before implementing this:

- verify which unit formats the CC1101 component accepts in YAML and substitutions;
- prefer numeric Hertz or one documented canonical representation;
- validate 433.92 MHz and 868.35 MHz examples against `esphome config`;
- add checks proving the radio configuration and emitted `gateway_frequency_hz` remain identical;
- retain an explicit schema/error path for unsupported frequencies.

### Gateway discovery from ESPHome events

A future discovery flow can detect ESPHome gateways that are not yet represented by a config entry. The integration would listen globally for `esphome.signalduino_ms`, identify an unknown `source_id`, and use event metadata such as `gateway_frequency_hz` to prefill a Home Assistant config flow.

Discovery should be user-confirmed rather than automatically creating entries because the RF event proves only that an event with a given source ID was received, not that the sender identity is authenticated. At least one received RF message is required; a silent gateway cannot be discovered from the current event-only contract.

Before implementing this:

- add a global listener that runs outside per-entry `source_id` routing;
- ignore events belonging to existing entries and deduplicate repeated discovery notifications;
- prefill `source_id`, frequency, and receive/transmit capability metadata when available;
- require explicit user confirmation before creating the config entry;
- extend ESPHome event metadata with `gateway_can_receive`, `gateway_can_transmit`, and optionally component/firmware version;
- define behavior for changed frequency or capabilities on a later event;
- add discovery, duplicate-notification, ignore, confirmation, and multi-gateway lifecycle tests.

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
- every schema or identity change updates the current-schema validator and tests; legacy persistence conversion is not implied;
- sensitive raw bits, addresses, commands, and gateway identifiers remain redacted from diagnostics as required.

## Status update rule

When a milestone changes:

1. update the corresponding roadmap phase or deferred item;
2. update the relevant architecture, protocol, ESPHome, multi-gateway, or testing document;
3. run the complete Python suite and applicable ESPHome validation;
4. record release findings and final acceptance in a review record; preserve completed records under `docs/archive/`.
5. do not mark work complete based only on code presence; verify acceptance criteria and known limitations.
