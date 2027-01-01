# ESPHome Gateway Device Link Review

## Baseline and scope

- Baseline: the current uncommitted workspace.
- Scope: native ESPHome event `device_id`, Home Assistant device-registry ownership checks, gateway `via_device_id`, lifecycle idempotence, and unlinked fallback behavior.

## Design

The integration does not infer the ESPHome device from a name, hostname, source ID, or MAC address. It uses the Home Assistant registry `device_id` that ESPHome already attaches to native `homeassistant.event` events.

Before linking, HA SignalDuino verifies:

1. the referenced device exists;
2. one of its config entries belongs to the `esphome` domain;
3. the HA SignalDuino gateway service device exists;
4. source and target are distinct devices;
5. the same link is not already present.

Only then is `via_device_id` updated on the gateway service device. The ESPHome and gateway devices retain separate registry identities.

## Fallback behavior

Missing, unknown, offline, renamed, or non-ESPHome device references do not fail setup or reception. The gateway remains available without a parent link and can be linked by a later valid event.

## Validation

- Link creation and repeated-event idempotence are covered.
- Missing and unknown devices are covered.
- A device owned by another integration is rejected.
- 210 Python tests pass.
- `git diff --check` passes.

## Decision

Dynamic native-event linking is accepted without config-entry schema or identity migration.
