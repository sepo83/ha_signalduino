# Final Review

> **Archived release-review record.** This document records completed reviews and is not a source for current status. Current implementation boundaries live in `ARCHITECTURE.md` and `DEVELOPMENT.md`; open long-term work lives in `BACKLOG.md`.

## Reviewed revisions

| Review | Scope at collection / baseline | Accepted revision | Result |
| --- | --- | --- | --- |
| Phase 9 full review (FR-001–FR-011) | Finding collection began with `9a5cbcb`; the complete working system was reviewed through the final remediation series. | `a840174` | Accepted with 120 Python tests and both ESPHome configuration validations passing. |
| Phase 12 delta review (FR-012–FR-014) | Baseline `2bb55c03e438021289037a62048ed96860945901`; collected target `38be0b7f51822bd91ba5751ba716cc244dbdb350`, including the clean target worktree. | `261c432` | Accepted with all three findings resolved and 123 Python tests passing. |

The Phase 12 collection target is the implementation state before FR-012–FR-014 remediation. The accepted revision is the validated post-remediation state. The present archival move changes documentation paths only and does not change the reviewed implementation.

This document records the Phase 9 final-review findings for `ha_signalduino`.

## Review state

- **Collection date:** 2026-12-25
- **Phase:** Final validation and release acceptance
- **Corrections allowed:** Yes, only for final validation failures
- **Python baseline:** 120 passing tests
- **Review method:** Static inspection of production Python, ESPHome C++/YAML, migrations, persistence, config flow, learning, receiver, registry/engine, entities, diagnostics, tests, and documentation
- **Decision:** Final release accepted; all findings are resolved and available Python/ESPHome validation passed

Finding collection and prioritized remediation are complete. Changes in this stage are limited to failures found during final validation and corresponding release documentation.

## Severity definitions

- **Critical:** data loss, security/privacy exposure requiring immediate containment, or a complete blocker for setup/migration.
- **High:** a currently advertised primary feature is unreliable or unusable.
- **Medium:** incorrect behavior, privacy concern, misleading capability, or significant missing verification.
- **Low:** inconsistent behavior or observability with limited functional impact.

## Findings

### FR-001 — Weather entity lifecycle

- **Severity:** High
- **Status:** Confirmed
- **Affected:** `entities/weather.py`
- **Observation:** `Weather0_1Sensor.async_added_to_hass()` uses `self._area_id`, but the constructor never initializes that attribute.
- **Evidence:** Adding an approved Weather 0.1 or Weather 0.4 sensor reaches the unconditional `apply_sender_area(..., self._area_id)` call and raises `AttributeError`, regardless of whether an area exists. `Weather0_1Sensor.__init__` assigns no `_area_id`, and `tests/` contains no lifecycle test for this class.
- **Risk:** Approved weather entities cannot reliably finish the Home Assistant entity-add lifecycle. The supported weather entity path may be nonfunctional at runtime.
- **Acceptance criterion:** Each approved weather sensor completes `async_added_to_hass()` with `area_id` both present and absent; listener registration, initial state, and area assignment are verified.

### FR-002 — Protocol 0.4 accepts undecodable frame lengths

- **Severity:** High
- **Status:** Confirmed
- **Affected:** `protocols.py`, `itv1.py`, `receiver.py`
- **Observation:** Protocol 0.4 declares 32–36-bit frames as valid, while its payload decoder accepts exactly 32 bits.
- **Evidence:** Compatibility decoding returns 33–36-bit frames. `dispatch_approved_frame()` classifies these as payload frames, receives `None`, publishes no payload, and still returns the payload destination. Direct reproduction for a 36-bit `DecodedFrame` produced `payload: None`, `destination: payload`, and `published: False`.
- **Risk:** A substantial part of the declared 0.4 frame range can be learned and approved but never update weather entities. A reception may appear successful while no usable payload is produced.
- **Acceptance criterion:** Every frame accepted by Protocol 0.4 is either decoded and published, or rejected with an explicit, testable diagnostic outcome before approval/dispatch.

### FR-003 — Diagnostics redaction leaks device keys

- **Severity:** Medium
- **Status:** Resolved
- **Affected:** `diagnostics.py`, `device_options.py`, tests for diagnostics
- **Observation:** Redaction checks dictionary values by field name, but pending and approved devices are keyed by `device_key`, which includes the stable sender address.
- **Evidence:** Keys such as `ev1527_<binary address>` or `weather0.4_P0.4#<sensor id>` remain unchanged. Existing tests use generic map keys and do not detect this exposure.
- **Risk:** Exported diagnostics can disclose stable RF identifiers despite the documented privacy requirement.
- **Acceptance criterion:** Diagnostics contain no sender-derived map key or stable address in pending/approved device representations, while protocol and non-sensitive status metadata remain available.
- **Validation:** 107 Python tests pass; `git diff --check` passes.

### FR-004 — Raw RF messages are emitted to normal logs

- **Severity:** Medium
- **Status:** Resolved
- **Affected:** `event.py`, `esphome/signalduino_rx.yaml`
- **Observation:** ESPHome logs complete serialized messages, and Home Assistant logs raw event/message data. The sample also enables debug logging and raw receiver dumping.
- **Evidence:** ESPHome formats `x.c_str()` directly; Home Assistant log statements include `event_data` or `message`; the shared YAML sets `logger.level: DEBUG` and `dump: raw`.
- **Risk:** Logs can expose source IDs, stable addresses, commands, payload patterns, and complete RF captures.
- **Acceptance criterion:** Default operation emits no full raw message, event payload, sender address, or command at normal debug/warning levels; any retained diagnostics use bounded, redacted summaries.

### FR-005 — Persisted receive capability is not enforced

- **Severity:** Medium
- **Status:** Resolved
- **Affected:** `config_flow.py`, `models.py`, `event.py`, `sensor.py`
- **Observation:** `gateway_can_receive` is collected and persisted but not consulted by reception setup or callback processing.
- **Evidence:** Every entry registers the ESPHome listener and processes matching `source_id` events even if receive capability is false.
- **Risk:** A TX-only or receive-disabled gateway receives and dispatches RF events contrary to its configured capability. The capability field is misleading.
- **Acceptance criterion:** A receive-disabled entry processes no receiver events and creates no receive-dependent entities; tests prove isolation from another receive-enabled entry.

### FR-006 — Multiple candidates from one burst can overwrite each other

- **Severity:** Medium
- **Status:** Resolved
- **Affected:** `event.py`, `learning.py`
- **Observation:** The frame loop keeps one initial options snapshot. Each candidate update is derived from the same stale snapshot.
- **Evidence:** A message containing multiple distinct unknown frames can produce two candidate updates, and the second options replacement can omit the first newly inserted candidate.
- **Risk:** Learning can silently lose senders from a multi-frame or multi-device burst.
- **Acceptance criterion:** A synthetic burst containing two distinct unknown device keys yields two pending candidates after processing, with both retained through the options update cycle.

### FR-007 — Sender approval activity is never emitted

- **Severity:** Medium
- **Status:** Resolved
- **Affected:** `config_flow.py`, `entities/events.py`
- **Observation:** `GatewayActivityEvent` declares `sender_approved`, but successful options-flow approval does not emit it.
- **Evidence:** Approval stores the sender and returns from the flow. No runtime call emits `sender_approved`.
- **Risk:** Logbook and automation consumers cannot observe successful approvals consistently with detection, rejection, removal, and learning state.
- **Acceptance criterion:** Exactly one `sender_approved` activity is emitted per successful approval with relevant entry/device metadata, and none is emitted for rejection.

### FR-008 — ESPHome sync detection can miss valid sync positions

- **Severity:** Medium
- **Status:** Resolved
- **Affected:** `esphome/components/signalduino_ms/signalduino_ms.cpp`
- **Observation:** A sync candidate is rejected when it occurs once, and the pair search is bounded by `sequence_count - 40` and a maximum of 120 positions rather than the full retained sequence.
- **Evidence:** A valid grouped 40-pulse capture searches zero positions; a 50-pulse capture searches ten positions. A single qualifying sync occurrence is rejected by the occurrence-count condition.
- **Risk:** `SP` and sync-derived diagnostics can be incorrect even when the retained pattern table and `D` contain a valid protocol sync.
- **Acceptance criterion:** A valid qualifying sync pattern is reported as `SP=<index>` regardless of appearing once or after the early search window, with fixture and C++/Python contract coverage.

### FR-009 — Home Assistant behavior lacks executable lifecycle coverage

- **Severity:** Medium
- **Status:** Resolved
- **Affected:** `tests/`, historical phase-status documentation, `docs/TESTING.md`
- **Observation:** The current Python suite exercises pure models, parsing, protocol logic, and helper functions but not actual Home Assistant platform/entity lifecycle behavior.
- **Evidence:** FR-001 is immediately reachable from `async_added_to_hass()` and is not detected. Config-flow approval, entity addition/removal, reload/unload, and device-registry deletion are not executed by the suite.
- **Risk:** Runtime-only integration failures can remain hidden behind a green pure-Python suite and completed phase status.
- **Acceptance criterion:** Executable tests cover entity setup/removal for active entity classes, options-flow approval/rejection, config-entry reload/unload, and device-registry deletion.

### FR-010 — Stop controls can report an inactive transition

- **Severity:** Low
- **Status:** Resolved
- **Affected:** `button.py`, `entities/learning.py`
- **Observation:** Stop controls ignore the boolean result of `stop_learning()` and always publish `learning_ended`.
- **Evidence:** Stop while already inactive, or a repeated switch-off action, can still emit a manual learning-end activity.
- **Risk:** Activity history and automations can report learning transitions that did not occur.
- **Acceptance criterion:** `learning_ended` is emitted exactly once for a real active-to-inactive transition, and repeated stop actions emit no false end activity.

### FR-011 — Phase and milestone status are inconsistent

- **Severity:** Low
- **Status:** Resolved
- **Affected:** historical phase-status documentation, `docs/ROADMAP.md`
- **Observation:** The historical detailed status record marked Phase 8 complete and Phase 9 in progress, while the roadmap still described Phase 8 as in progress and Phase 9 as not started. The former record could still contain stale “next step” text.
- **Evidence:** Documentation work listed as remaining in the roadmap already existed, and the detailed historical status had advanced to final review.
- **Risk:** New sessions can select obsolete work or treat the final review as unstarted.
- **Acceptance criterion:** Both documents report identical current phase status, completed milestones, and immediate next action, with no contradictory next-step text.

## Verified strengths

- Gateway routing checks `source_id` before parsing or decoding.
- Runtime state is isolated per config entry through `ConfigEntry.runtime_data`.
- Sender identifiers include gateway context and prevent same-address device collisions across gateways.
- Protocol 0 remains opt-in and disabled by default.
- `event.py` contains no concrete protocol decoder or payload branches.
- Registry ordering, frequency prioritization, identity hooks, and payload hooks are structurally present.
- Unknown senders require active learning and explicit approval before entity creation.
- Legacy options and weather keys have migration/compatibility paths.
- ESPHome remains protocol-neutral.
- `MS`, `MU`, and `MC` are modelled separately while unsupported formats are rejected at runtime.
- Known captures and positive/negative protocol cases are covered by pure-Python tests.
- English architecture, protocol, ESPHome, testing, and multi-gateway guidance is available.

## Deferred or bounded non-findings

The following are documented product boundaries rather than current review findings:

- active `MU` and `MC` decoding;
- cross-gateway deduplication or automatic merging;
- Home Assistant TX/protocol encoding;
- arbitrary protocol-generated entities;
- a host-side C++ fixture runner;
- real-hardware timing validation and browser-driven Home Assistant acceptance testing;
- conservative handling of ambiguous legacy registry devices;
- Protocol 0 false-positive risk while it remains opt-in.

## Confirmed remediation order

1. FR-001 and FR-002: reproduce, regression-test, and remediate the confirmed high-severity weather failures first.
2. FR-003 and FR-004: confirm privacy exposure and prevent sender/source data leakage from diagnostics and default logs.
3. FR-006: confirm and prevent candidate loss in multi-frame learning.
4. FR-005, FR-007, FR-008, and FR-009: confirm capability enforcement, activity semantics, ESPHome sync coverage, and Home Assistant lifecycle test gaps.
5. FR-010 and FR-011: resolve false learning-end events and documentation status drift.

This order is confirmed for the remediation stage. No implementation change has been authorized or applied during finding confirmation.

## Remediation record

FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, FR-008, FR-009, and FR-010 have been remediated and validated by regression tests. Other findings remain unmodified.

- **FR-001 change:** `Weather0_1Sensor` now initializes `_area_id` from the persisted approved-device data, matching the event-entity lifecycle.
- **FR-001 regression:** `test_weather_entities_initialize_stored_area` failed before the fix and passes afterward.
- **FR-002 change:** Protocol 0.4 now decodes the first 32 payload bits for every registry-accepted 32–36-bit frame, preserving up to four additional frame bits without silently dropping the payload update.
- **FR-002 regression:** `test_protocol_0_4_dispatches_all_registered_frame_lengths` failed for 33–36 bits before the fix and passes afterward for all five lengths.
- **FR-003 change:** diagnostic redaction now replaces sender-derived keys inside `approved_devices` and `pending_devices` with numbered redacted placeholders while preserving protocol/status metadata.
- **FR-003 regression:** the diagnostics test now uses realistic device keys and failed before the fix because those keys remained visible; it passes afterward.
- **FR-004 change:** Home Assistant logs no longer include raw event data, full messages, or sender-derived device keys. ESPHome defaults now use `INFO`, disable raw receiver dumping, and no longer log the full formatted message while preserving native event delivery.
- **FR-004 regression:** `test_privacy` verifies both Python and ESPHome default configurations do not contain the removed raw-data log paths.
- **FR-005 change:** receive-disabled gateways now forward only the gateway activity event platform. The event platform still exposes gateway-level activity but creates no approved sender entities and returns before registering the RF event listener.
- **FR-005 regression:** `test_receive_disabled_gateway_has_no_receive_entities_or_listener` verifies event-only platform selection and that the receive-capability return precedes RF listener registration.
- **FR-006 change:** the event handler advances its local options snapshot after every persisted candidate, so a later frame in the same burst no longer starts from stale options and overwrites an earlier candidate.
- **FR-006 regression:** `test_learning_burst_retains_multiple_new_candidates` proves that two distinct candidates from one burst remain in `pending_devices` and verifies the handler advances its options state.
- **FR-007 change:** successful options-flow approval now emits exactly one `sender_approved` gateway activity with sender key, protocol, encoding, name, and role; rejection continues to emit only `sender_rejected`.
- **FR-007 regression:** `test_sender_approval_emits_exactly_one_activity` verifies one approval call in the approval branch and no approval call in the rejection branch.
- **FR-008 change:** `detect_sync_pattern` now accepts a qualifying pattern occurring once and scans every adjacent pair in the retained pulse sequence instead of stopping after the former `sequence_count - 40`/120-position window.
- **FR-008 regression:** `test_esphome_sync_contract_covers_single_and_late_occurrences` verifies the C++ contract for single and late syncs and parses corresponding 40- and 160-pulse MS messages through Python.
- **FR-009 change:** `tests/test_lifecycle.py` provides a local minimal Home Assistant API harness and executes platform setup/unload, every active entity add/remove lifecycle, options approval/rejection, and device-registry removal without requiring a Home Assistant installation.
- **FR-009 regression:** six lifecycle tests verify capability-aware forwarding, listener cleanup, significant-change reload behavior, event-only receive-disabled setup, one approval activity, and approved-device removal from options and runtime.
- **FR-010 change:** stop buttons and switches now publish `learning_ended` only when `stop_learning()` reports a real active-to-inactive transition.
- **FR-010 regression:** `test_repeated_learning_stops_emit_one_end_activity_each` verifies repeated button and switch stops produce exactly one manual end activity per real transition.
- **FR-011 change:** `ROADMAP.md`, the former detailed phase record, `DEVELOPMENT.md`, and `TESTING.md` now reported Phase 8 complete, Phase 9 in final validation, the 120-test baseline, and one synchronized immediate next action.
- **FR-011 regression:** documentation consistency search found no obsolete Phase 8/9, baseline, or next-step status outside historical finding observations.
- **Validation:** 120 Python tests pass; `git diff --check` passes; ESPHome `config` passes for both 433.92 MHz and 868.35 MHz wrappers using temporary test secrets, which were removed afterward. A host C++ fixture runner and real-hardware validation remain documented bounded non-findings.

## Phase 12 delta review (Phases 10–11)

- **Review state:** Complete; all delta findings resolved and revalidated
- **Baseline revision:** `2bb55c03e438021289037a62048ed96860945901`
- **Target revision:** `38be0b7f51822bd91ba5751ba716cc244dbdb350`
- **Target worktree at collection:** clean; staged, unstaged, and untracked production files were absent
- **Delta:** 45 files changed, including removal of `itv1.py`, dedicated hook/weather/fallback modules, schema cleanup, and test/doc reorganization
- **Collection validation:** 119 Python tests passed; `python -m compileall -q .` and `git diff --check` passed
- **Final validation:** 123 Python tests pass after four new regressions; `python -m compileall -q .` and `git diff --check` pass
- **Excluded follow-up:** ESPHome was not revalidated because the reviewed delta contains no ESPHome or wire-contract changes

### FR-012 — Fresh-install boundary was normalized during setup

- **Severity:** Medium
- **Status:** Resolved
- **Affected:** `__init__.py`, `config_flow.py`, `migrations.py`, fresh-install documentation
- **Observation:** Setup used `setdefault()` to repair partial gateway data and options, while the documented Phase 11 boundary required incomplete current entries to be rejected. New config entries also depended on that setup-time normalization because the config flow created no options.
- **Evidence:** Version-2 entries with partial data or options reached platform setup and were completed from defaults; strict schema validation did not guard an already-current entry. The validator accepted permissive scalar types and records whose map key did not match their encoding/address.
- **Resolution:** Fresh config flow creation now persists complete current options. Setup and migration validate both gateway data and options and reject incomplete entries without mutation. The schema validator enforces registry IDs, strict scalar types, canonical `encoding_address` keys, and complete device records.
- **Regression:** `test_config_flow_creates_complete_current_options`, `test_setup_rejects_partial_current_entries_without_normalizing`, and expanded migration-schema tests cover the accepted and rejected paths.

### FR-013 — Test reorganization left intentionally non-discovered methods

- **Severity:** Low
- **Status:** Resolved
- **Affected:** `tests/test_itv1.py`, `tests/test_protocol_fallback.py`
- **Observation:** Two fallback regressions had been moved to `tests/test_protocol_fallback.py`, while their old method bodies remained under names that `unittest` did not discover. One retained body contained stale synthetic expectations.
- **Evidence:** `moved_captured_doorbell_ms_is_generic_ring_frame()` and `_moved_raw_burst_without_sync_is_forwarded_as_generic_frame()` were not executed; only the corresponding fallback-module tests ran.
- **Resolution:** The dead methods were removed from `tests/test_itv1.py`; their active regressions remain in `tests/test_protocol_fallback.py`.
- **Validation:** The combined ITv1 and fallback modules pass 15 tests after removal.

### FR-014 — Unrelated terminal auto-approval setting entered the delta

- **Severity:** Low
- **Status:** Resolved
- **Affected:** `.vscode/settings.json`
- **Observation:** The Phase 10–11 delta added a workspace terminal auto-approval rule for one validation command, although it was unrelated to integration behavior, refactoring architecture, or tests.
- **Resolution:** The rule was removed from `.vscode/settings.json`; validation commands require no custom permission rule.
- **Validation:** Workspace search finds no terminal auto-approval setting, and the full test/diff validation remains successful.

## Phase 12 remediation and release decision

FR-012 through FR-014 were resolved individually, then validated together. No unresolved critical, high, medium, or low findings remain in the Phase 10–11 delta. The explicit fresh-install boundary is now consistent across code, tests, and documentation. Phase 12 release acceptance is approved.
