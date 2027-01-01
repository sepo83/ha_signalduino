# ESPHome Contract Version Review

## Baseline and scope

- Baseline: release commit `7a8e771` plus the current uncommitted workspace.
- Scope: ESPHome event metadata, Python parsing, receiver compatibility checks, diagnostics, translations, fixtures, tests, and update documentation.

## Compatibility policy

- Current major contract: `1`.
- Supported range: `1` through `1`.
- Current `signalduino_ms` C++ component major: `1`.
- Supported C++ component range: `1` through `1`.
- Missing version: accepted as `legacy_compatible`.
- Invalid version metadata: diagnosed as malformed event metadata.
- Unsupported reported major: rejected before protocol decoding and diagnosed as `contract_incompatible`.
- Unsupported embedded `CV` major: rejected independently before protocol decoding and diagnosed with `unsupported_component_version`.
- Optional backward-compatible event additions do not require a major increment.
- Field removal, changed meaning, or serialized-message changes require an explicit major-contract review.

## Findings

No blocking findings remain.

- Existing unversioned ESPHome nodes continue working without a flash.
- A new integration build accepts contract 1 YAML.
- A future integration with another supported range can distinguish legacy, current, and unsupported firmware.
- The ESPHome release version is not used as a compatibility proxy.
- Contract diagnostics do not expose raw RF payload data.
- Existing config-entry schema and persisted device identifiers remain unchanged.

## Validation

- 205 Python tests pass.
- Both 433.92 MHz and 868.35 MHz ESPHome configurations pass `esphome config` with temporary secrets.
- Contract 1 is linked to the shared fixture version and checked against both YAML examples.
- C++ `SIGNALDUINO_MS_COMPONENT_VERSION` is linked to the Python constant of the same name and to each shared `MS` fixture's `CV` marker.
- The 433.92 MHz firmware passes a full `esphome compile`, proving the versioned C++ serializer compiles.
- Positive legacy/current and negative malformed/unsupported cases are covered.
- `git diff --check` passes.

## Decision

Contract and component major versioning are accepted. Integration updates do not require an ESPHome flash while the node remains legacy-compatible or reports supported major versions. A future documented YAML-contract or C++-component major mismatch is the explicit point at which a deliberate firmware update is required.
