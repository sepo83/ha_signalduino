# Delta Review v0.4.0

## Baseline and scope

- Baseline tag: `v0.3.0`
- Target: `v0.4.0` release candidate
- Review scope: complete committed and working-tree delta from `v0.3.0`
- Included areas: protocol registry, WH31 decoder, receiver, entity lifecycle, persistence migration, tests, protocol matrix, and release metadata

## Findings and resolution

### Existing 0.3.x default whitelists did not enable WH31

Complete version-2 entries retained their persisted 0.3.x whitelist, so a newly default-enabled protocol 125 would still be filtered.

Resolution:

- advanced config entries and options to schema version 3;
- added a narrow version-2 migration for complete 0.3.x entries;
- copied the new default whitelist only when the stored set exactly matched the former 0.3 defaults;
- preserved customized whitelists unchanged;
- added migration and lifecycle regression coverage.

### Release metadata still reported 0.3.0

The implementation delta still advertised version `0.3.0`, with no 0.4.0 changelog section.

Resolution:

- updated `manifest.json` to `0.4.0`;
- added the 0.4.0 changelog section;
- updated current validation baselines.

### README still rejected the supported 0.3.x upgrade

The README continued to state that all pre-current entries were unsupported after the explicit version-2 migration had been added.

Resolution:

- documented the narrow 0.3.x-to-3 migration;
- retained rejection guidance for older, incomplete, or legacy schemas.

## WH31 acceptance

Protocol 125 is stable and enabled by default after:

- reference-capture decoder coverage;
- CRC-8 and Sum-8 validation;
- protocol-204 separation;
- channel-aware stable identity;
- receiver, learning, approval, restoration, and live entity updates;
- successful live validation of one WH31 sender on two channels.

The channel is part of device identity and displayed in device metadata and entity attributes.

## Validation

- `python -m unittest discover -s tests -t . -p 'test_*.py'`: 168 tests passed.
- `git diff --check`: passed.
- Existing 0.3.x default and customized whitelist migrations are covered.
- Existing validation evidence remains applicable for both ESPHome examples because this delta does not change the firmware or serialized message contract.

## Release decision

Accepted for release 0.4.0 after all delta-review findings were resolved.
