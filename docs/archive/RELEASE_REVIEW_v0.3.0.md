# Release Review: v0.3.0

## Baseline

- Previous accepted tag: `v0.2.1` at the start of the release delta.
- Release candidate: the completed v0.3.0 working tree, including release metadata updates.
- Delta scope: Fine Offset WH24 / WH65 protocol 204, byte-aligned `MN` reception, 868.35 MHz packet-mode ESPHome configuration, weather entities, lifecycle and decoder coverage, documentation, licensing, attribution, and branding.

## Review scope

The delta from `v0.2.1` and directly affected Python, ESPHome C++/YAML, persistence, receiver, entity, translation, privacy, test, and documentation paths were reviewed. Existing completed architecture and deferred-milestone status in `ARCHITECTURE.md` and `ROADMAP.md` were also checked for consistency.

## Findings

No release-blocking findings remain. Protocol 204 is restricted to registered `MN` capture decoding, validates CRC before payload publication, uses stable station identity, and remains isolated from protocol-neutral event orchestration.

Known limitations are unchanged and remain documented: no host-side C++ fixture runner, no transmission path, no cross-gateway deduplication, and no active `MU` or `MC` reception.

## Validation

- `python -m unittest discover -s tests -t . -p 'test_*.py'`: 148 tests passed.
- `esphome config esphome/signalduino_rx_433.yaml`: passed with temporary test secrets.
- `esphome config esphome/signalduino_rx_868.yaml`: passed with temporary test secrets.
- `esphome compile esphome/signalduino_rx_433.yaml`: passed.
- `esphome compile esphome/signalduino_rx_868.yaml`: passed.
- `git diff --check`: passed after all release edits.
- Temporary `esphome/secrets.yaml` was removed.

## Decision

Approve the candidate for release as `0.3.0` and tag it `v0.3.0` after committing the final release metadata and this review record.
