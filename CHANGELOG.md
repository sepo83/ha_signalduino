# Changelog

All notable changes to **HA SignalDuino** (`ha_signalduino`) are documented here.

## 0.6.1 — 2027-01-01

### Fixed

- Updated Home Assistant device-registry lookups for config-entry-scoped identifiers and `DeviceEntry.config_entry_id`.
- Registered gateway service devices before sender platforms and linked sender devices through concrete `via_device_id` values instead of the deprecated `via_device` parameter.
- Fixed gateway-to-ESPHome linking and sender-area updates with the current Home Assistant registry API.

### Validation

- 214 Python tests pass.
- `python -m compileall -q -f .` and `git diff --check` pass.

## 0.6.0 — 2027-01-01

### Added

- Added GitHub Actions validation for the complete Python suite and both ESPHome example configurations.

### Changed

- Reduced unsupported ambient RF frames from warning-level log entries to debug-level diagnostics; valid sender updates remain unchanged.
- Made payload entity descriptions and protocol-specific metadata registry-driven.
- Replaced the mixed completed/future roadmap with a prioritized long-term backlog.
- Shortened user documentation and separated archived review evidence from current guidance.
- Standardized the user-facing integration, gateway, notification, and documentation name as **HA SignalDuino** while preserving the `ha_signalduino` technical identifiers and upstream **SIGNALduino** attribution.
- Limited protocol selection and decoding to formats compatible with each gateway frequency, and filtered new config-entry defaults accordingly.
- Added independent ESPHome event-contract versioning. Contract 1 is reported by current YAML examples, the 433 MHz `signalduino_ms` C++ serializer embeds `CV=1`, older unversioned firmware remains accepted, and unsupported future contracts are rejected with gateway diagnostics.
- Added Home Assistant custom-integration manifest metadata and HACS root-repository metadata; refreshed installation, support, compatibility, and supported-device documentation.
- Linked HA SignalDuino gateway service devices to their verified ESPHome device through the native event `device_id`, without merging device identities.

### Fixed

- Prevented sender addresses from leaking through exported runtime diagnostics.
- Diagnosed byte-aligned `MN` packets separately from `MS` pulse captures.
- Added the missing payload-decoding status to the RF status entity contract.
- Enforced configured gateway frequency for legacy events without frequency metadata and for protocol 0 fallback.
- Made historical default-whitelist migrations frequency-aware and rejected unsupported persisted gateway frequencies.
- Removed the unused `radio_frequency` Home Assistant manifest dependency.

### Validation

- 213 Python tests pass.
- Both ESPHome configurations pass `esphome config` with ESPHome 2026.12.3.
- `python -m compileall -q -f .` and `git diff --check` pass.

## 0.5.1 — 2027-01-01

### Fixed

- Fixed FreeTec protocol 32.1 demodulation for Ralf9's absolute 150 µs clock definition.
- Prevented live FreeTec doorbell captures from being claimed by the broader ITv1/EV1527 protocol-3 timing.
- Added regression coverage for FHEM-equivalent addresses `P32#371BA3` and `P32#B6B3A3`.

### Validation

- 189 Python tests pass.
- A real doorbell capture is now learned as protocol 32.1.
- `git diff --check` passes.

## 0.5.0 — 2027-01-01

### Added

- Stable Fine Offset WH25 / WH25A / WH32B protocol 205 reception over 868.3/868.35 MHz `MN` FIFO packets.
- Sum-8 validation and optional protocol-205.1 reversed-nibble XOR bitsum handling.
- Stable sender identity and Home Assistant temperature, humidity, pressure, and battery entities.
- Live `SD_WS_205` regression captures and receiver/learning/approval lifecycle coverage.

### Changed

- Protocol 205 is enabled by default for new entries. Complete 0.4.x schema-3 default entries are selectively migrated to schema 4 so they also gain protocol 205; customized whitelists remain unchanged.
- Pressure is exposed as a measurement entity in hPa.

### Notes

- Live protocol-205 frames currently carry battery bit 12 as `0`, which Ralf9/FHEM maps to low battery.
- Battery polarity remains an open comparison point, but the protocol implementation and other live values are accepted.

### Validation

- 186 Python tests pass.
- A real WH25 `SD_WS_205` sender produced plausible temperature, humidity, and pressure values.
- `git diff --check` passes.

## 0.4.0 — 2027-01-01

### Added

- Stable Fine Offset WH31/DP50 protocol 125 reception over byte-aligned 868.35 MHz `MN` packets.
- CRC-8 and Sum-8 validation, channel-aware sender identity, and Home Assistant temperature, humidity, and battery entities.
- Complete SIGNALduino/RFFHEM protocol support matrix with registry drift coverage.
- Shared Fine Offset CRC helper reused by protocols 125 and 204.

### Changed

- Protocol 125 is enabled by default for new config entries after successful live testing of one sender on two channels.
- Config entries and options advance to schema version 3. Complete 0.3.x default entries selectively gain protocol 125 during migration; customized whitelists remain unchanged.
- WH31 channels are visible in device metadata and weather entity attributes and keep same-ID senders on different channels as separate devices.

### Fixed

- Existing 0.3.x installations that retained the former default whitelist now receive the newly default-enabled WH31 protocol after migration.

### Validation

- 168 Python tests pass.
- The WH31 reference captures and a real sender on two channels pass decoder, identity, learning, approval, and entity tests.
- `git diff --check` passes.

## 0.3.0 — 2026-12-26

### Added

- Validated Fine Offset WH24 / WH65A/B Protocol 204 reception over byte-aligned `MN` packets on a dedicated 868.35 MHz CC1101 gateway.
- Protocol-204 CRC validation, stable station identity, and Home Assistant weather entities for temperature, humidity, wind, gust, rainfall, UV index, illuminance, and battery state.
- GPL-3.0-or-later licensing, third-party attribution, and Home Assistant integration branding assets.

### Changed

- The 868.35 MHz ESPHome example now uses CC1101 packet/FIFO reception with a 20-byte `B20` packet width and emits protocol-neutral `MN` events.
- The packet logger uses ESPHome's debug logging level, while preserving the protocol-neutral event format.

### Fixed

- The 868 MHz packet path and protocol-204 decoder were confirmed with a real 20-byte WH24/WH65 FIFO capture and a full ESPHome firmware compile.
- Weather entities now preserve stable protocol metadata and safely expose the added Protocol-204 measurements.

### Validation

- 148 Python tests pass.
- Both ESPHome frequency examples pass `esphome config` validation.
- Both the 433.92 MHz and 868.35 MHz ESPHome firmware variants pass a full compile.
- `git diff --check` passes.

### Notes

- Protocol 204 is enabled by default for new config entries and remains prioritized for 868.35 MHz gateways.
- FHEM names, rooms, groups, and UI-only attributes are not imported; approve the learned station and configure Home Assistant metadata explicitly.

## 0.2.1 — 2026-12-26

### Changed

- Weather 0.1 now follows the RFFHEM pulse timing, CUL framing, Mebus CRC, ABS700, TCM97..., and AURIOL payload behavior.
- Weather 0.1 sender keys now include the decoded model, for example `P0.1#Mebus:9B`, so different wire formats with equal numeric IDs remain separate.

### Fixed

- Weather 0.1 payload decoding no longer assumes a humidity field and no longer accepts CRC-invalid frames as Mebus.
- Weather 0.1 entities handle model-specific optional channel, mode, and trend attributes safely.

### Breaking change

Existing Weather 0.1 approvals using the former `P0.1#<bits>` address are not migrated. Relearn and reapprove the sensor once after upgrading.

## 0.2.0 — 2026-12-25

### Added

- Multi-gateway config entries with independent `source_id`, frequency, capabilities, runtime state, and diagnostics.
- Declarative protocol registry and generic pulse demodulation engine for ITv1, FreeTec 32.1, Protocol 41, Weather 0.1, and Weather 0.4.
- Gateway-scoped sender identifiers, device areas, service-device metadata, and redacted config-entry diagnostics.
- Typed `MS`/`MU`/`MC` message models, strict parser errors, shared ESPHome/Python fixtures, and frequency-prioritized protocol selection.
- Complete standalone ESPHome Device Builder examples for 433.92 MHz and 868.35 MHz, with gateway-specific API secret names.
- Optional protocol-0 fallback, kept disabled by default.
- Executable Home Assistant lifecycle tests and final delta-review coverage.

### Changed

- Protocol 0.1 is enabled for new config entries by default; Protocol 0.4 remains opt-in.
- Learning is controlled by one automatable switch; the redundant start/stop buttons were removed.
- Sender payload decoding and entity updates are separated from `event.py` through registry hooks and runtime listeners.
- Existing protocol-specific logic was split into dedicated hook, weather, and fallback modules.
- ESPHome `HA SignalDuino: MS;...` output is available at DEBUG level, while normal logging remains INFO and raw dumping remains opt-in.
- The current gateway/service device cannot be removed through sender deletion; approved senders remain individually removable.

### Fixed

- Weather entity lifecycle and stable device-area initialization.
- Payload decoding for all registered Weather 0.4 frame lengths.
- Loss of candidates learned from multi-frame bursts.
- Privacy leakage through diagnostics keys and normal raw RF logging.
- Receive-capability enforcement, sender approval activity, repeated learning-stop events, and ESPHome late/single sync detection.
- Translation consistency, reload signatures, scoped device deletion, and current-schema rejection without partial normalization.
- Invalid payloads are diagnosed as `payload_decode_failed` instead of appearing successfully dispatched.

### Validation

- 126 Python tests pass.
- Both ESPHome frequency examples pass `esphome config` validation.
- The available ESPHome firmware compile path was validated during the review.
- `git diff --check` passes.

### Breaking change

Version 0.2.0 intentionally supports the refactored fresh-install schema. Pre-refactor config-entry versions, incomplete options, legacy weather keys, and unscoped sender identifiers are not migrated. Existing unsupported installations must recreate the config entry and relearn/approve senders.

See [docs/archive/FINAL_REVIEW.md](docs/archive/FINAL_REVIEW.md) for the completed review record and [docs/BACKLOG.md](docs/BACKLOG.md) for open long-term work.
