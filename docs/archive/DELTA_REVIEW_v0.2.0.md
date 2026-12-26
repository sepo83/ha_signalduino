# Delta Review: v0.2.0 to v0.2.1

## Baseline and target

- Baseline tag: `v0.2.0` at `3d7cc0b4a2b08aa0c5d22418c97da8c6d1e9ee89`.
- Baseline merge base: `89969f841241f9e17490fc38c514103dd03866ed`.
- Reviewed committed target: `b05917c69172cadb365b60c6989f716a7bfd306f` (`b05917c`).
- Review scope: the 34 files changed since `v0.2.0`, plus the documentation cleanup in the reviewed worktree.
- The worktree was clean before documentation cleanup.

## Scope summary

The delta adds Weather 0.1 RFFHEM behavior, protocol 204 / WH24-WH65 reception, `MN` FIFO captures, nine weather entities, 868.35 MHz packet-mode ESPHome support, real-capture regression coverage, and consistent privacy-safe DEBUG logging.

## Findings

### DR-001 — Receiver status was stale in the roadmap

- Severity: Medium documentation defect.
- Observation: `docs/ROADMAP.md` said the active receiver accepted `MS` only even though `MN` capture reception is part of the delta.
- Resolution: current status now explicitly states `MS` and `MN` support.

### DR-002 — Test command could load tests outside the package bootstrap

- Severity: Low documentation defect.
- Observation: `docs/DEVELOPMENT.md` omitted `-t .` from `unittest` discovery, unlike `docs/TESTING.md`.
- Resolution: the command is now consistent and package-relative test imports are deterministic.

### DR-003 — Duplicate final-review archive

- Severity: Low maintainability/privacy-free documentation duplication.
- Observation: `docs/FINAL_REVIEW.md` was byte-identical to `docs/archive/FINAL_REVIEW.md`; internal documentation already linked to the archived copy.
- Resolution: the active duplicate was removed, eliminating 255 repeated lines.

### DR-004 — Historical refactoring phases obscured current status

- Severity: Low maintainability issue.
- Observation: `docs/ROADMAP.md` retained Phases 0–12 and repeated completed-review evidence, although the archived review already preserves that history.
- Resolution: the roadmap now focuses on current capabilities, completed Weather 0.1/Protocol 204 milestones, persistence boundaries, and deferred work. The current plan is 50 lines shorter.

### Accepted observation — Weather 0.1 TCM97 selection

A standalone TCM97 decoder exists, but normal 24-bit Weather 0.1 decoding follows the ABS700 branch. This is already documented as future model-selection work and is not a WH24/Protocol-204 blocker. A future change should add a real disambiguating capture before integrating that branch into automatic selection.

## Validation

- 148 Python tests pass.
- `python -m compileall -q .` passes.
- `esphome config` passes for both 433.92 MHz and 868.35 MHz examples.
- The 868.35 MHz firmware passes a full `esphome compile`, including the `MN` DEBUG formatter.
- `git diff --check` passes.
- Temporary ESPHome secrets were removed after validation.

## Documentation reduction

The cleanup removes 333 lines from five documentation files while preserving current operational and architectural guidance. Historical evidence remains in `docs/archive/FINAL_REVIEW.md`.

## Release decision

Approved. No blocking correctness, persistence, lifecycle, privacy, or identity findings remain in the `v0.2.0` delta. Protocol 204 is considered validated and may remain stable/default-enabled; it still requires normal future regression coverage and hardware-sensitive review when its radio configuration changes.
