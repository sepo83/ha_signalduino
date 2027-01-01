# HA SignalDuino Branding Review

## Baseline and scope

- Baseline: release commit `7a8e771` plus the current uncommitted workspace.
- Scope: user-facing integration naming, config and options flows, device metadata, notifications, logs, English/German translations, documentation, SVG branding, and generated PNG assets.

## Findings

No blocking findings remain.

- User-facing names consistently use **HA SignalDuino**.
- The technical domain, package path, event namespace, config-entry IDs, device identifiers, and entity unique-ID formats remain unchanged.
- **SIGNALduino** is retained for upstream firmware, protocol, and serialized-message attribution.
- Internal Python and C++ `SignalDuino...` symbols remain unchanged for compatibility.

## Validation

- 191 Python tests pass.
- English/German translation parity and branding regressions pass.
- 433.92 MHz and 868.35 MHz ESPHome configurations pass `esphome config` with temporary test secrets.
- Updated SVG assets were rendered to the existing PNG sizes and visually inspected.
- `git diff --check` passes.

## Decision

The naming milestone is accepted. Existing installations require no migration because persisted and technical `ha_signalduino` identifiers were not changed.
