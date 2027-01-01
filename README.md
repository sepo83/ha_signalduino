# HA SignalDuino

[![Latest release](https://img.shields.io/github/v/release/sepo83/ha_signalduino)](https://github.com/sepo83/ha_signalduino/releases)
[![License](https://img.shields.io/github/license/sepo83/ha_signalduino)](LICENSE)

![HA SignalDuino](assets/logo.svg)

HA SignalDuino is a custom Home Assistant integration for receiving 433.92 MHz ASK/OOK and dedicated 868.35 MHz 2-FSK messages through ESP32, CC1101, and ESPHome. The technical Home Assistant domain remains `ha_signalduino`.

Home Assistant routes ESPHome events by gateway, decodes enabled protocols, and exposes approved senders as event or weather entities. Unknown senders require a short learning window and explicit approval.

## Supported senders

- ITv1 / EV1527 / PT2262
- FreeTec PE-6946 and selected doorbells
- Auriol / Mebus weather sensors
- Fine Offset WH24 / WH65A/B
- Fine Offset WH31 / DP50
- Fine Offset WH25 / WH25A / WH32B

The 433.92 MHz and 868.35 MHz gateways have separate protocol defaults. Protocol 0 remains an opt-in heuristic fallback.

## Requirements

- Home Assistant 2026.12.0 or newer
- One ESP32 and CC1101 per gateway
- ESPHome with native API connectivity
- The supplied `signalduino_ms` external component for the 433.92 MHz example

See [ESPHome setup](docs/ESPHOME.md) for wiring, pins, secrets, tuning, and firmware validation.

## Install

### HACS

1. Add `https://github.com/sepo83/ha_signalduino` as an **Integration** custom repository.
2. Download HA SignalDuino and restart Home Assistant.

[Open HA SignalDuino in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=sepo83&repository=ha_signalduino&category=integration)

### Manual

Copy the repository into:

```text
/config/custom_components/ha_signalduino
```

Then restart Home Assistant.

## Configure ESPHome

Copy and customize one complete example:

- [433.92 MHz gateway](esphome/signalduino_rx_433.yaml)
- [868.35 MHz gateway](esphome/signalduino_rx_868.yaml)

Set unique `signalduino_source_id` values, matching frequencies, local secrets, and the correct board wiring. The 868 MHz example is a receive-only FIFO receiver; it does not use the 433 MHz pulse formatter.

Current event-contract version 1 is independent of the ESPHome release. Older unversioned nodes remain supported while their format is compatible; incompatible reported versions are diagnosed before decoding.

## Add a gateway

1. Open **Settings → Devices & services → Add integration**.
2. Select **HA SignalDuino**.
3. Enter the ESPHome `source_id`.
4. Select frequency and capabilities.

Each source ID represents one independent gateway. Compatible protocols are selected automatically for its frequency.

## Learn a sender

1. Open the integration options and select a learning duration.
2. Turn on **Learning mode**.
3. Operate the sender once.
4. Configure the pending candidate, assign a name/role/area, and approve it.

Unknown or rejected senders do not create entities. Remove an approved sender from the Home Assistant device page to relearn it.

## Compatibility and limitations

- Current entries require the version-4 config-entry/options schema.
- Supported 0.3.x and 0.4.x entries receive a narrow, frequency-aware migration.
- Valid packets from unsupported or unknown nearby transmitters are retained only in gateway diagnostics and debug logs.
- Radio payloads identify payload addresses but do not authenticate transmitters.
- Reception supports `MS` and registered `MN` capture formats.
- Home Assistant transmission, `MU`/`MC` reception, and cross-gateway correlation are not implemented.
- RF quality is a structural estimate, not authenticated RSSI.

See [current development status](docs/DEVELOPMENT.md#current-validation-status), [architecture](docs/ARCHITECTURE.md), and the [long-term backlog](docs/BACKLOG.md).

## Documentation

- [ESPHome setup](docs/ESPHOME.md)
- [Message formats](docs/MESSAGE_FORMATS.md)
- [Protocol support matrix](docs/PROTOCOL_MATRIX.md)
- [Adding protocols](docs/PROTOCOLS.md)
- [Multiple gateways](docs/MULTI_GATEWAY.md)
- [Testing](docs/TESTING.md)
- [Development](docs/DEVELOPMENT.md)

## Support

Report reproducible issues in the [GitHub issue tracker](https://github.com/sepo83/ha_signalduino/issues). Include relevant versions and redacted diagnostics. Never share Wi-Fi credentials, API keys, raw sender addresses, commands, or unredacted RF payloads.

## License and attribution

HA SignalDuino is licensed under [GPL-3.0-or-later](LICENSE). Protocol behavior is derived from the GPL-licensed SIGNALduino and RFFHEM projects; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
