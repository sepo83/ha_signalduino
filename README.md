# HA SignalDuino

[![Latest release](https://img.shields.io/github/v/release/sepo83/ha_signalduino)](https://github.com/sepo83/ha_signalduino/releases)
[![License](https://img.shields.io/github/license/sepo83/ha_signalduino)](LICENSE)

![HA SignalDuino](assets/logo.svg)

**HA SignalDuino** is a custom Home Assistant integration for receiving 433.92 MHz ASK/OOK and dedicated 868.35 MHz 2-FSK radio messages through an ESP32 and CC1101 running ESPHome. Its technical Home Assistant domain remains `ha_signalduino`.

The 433.92 MHz gateway groups raw pulse timings into `MS` messages. The dedicated 868.35 MHz gateway emits byte-aligned `MN` packets from the CC1101 FIFO. Home Assistant routes each format by gateway, decodes registered protocols, and exposes only explicitly approved senders as devices and entities.

## Supported devices

The current registry includes:

- ITv1 / EV1527 / PT2262 (Protocol 3)
- FreeTec PE-6946 doorbell (Protocol 32.1)
- Elro / Kangtai / Unitec-compatible doorbell (Protocol 41)
- Auriol / Mebus weather sensor v2 (Protocol 0.1)
- Auriol Z31092 weather sensor v5 (Protocol 0.4)
- Fine Offset WH24 / WH65A/B weather station (Protocol 204, 868.35 MHz 2-FSK)
- Fine Offset WH31 / DP50 weather sensor (Protocol 125, 868.35 MHz 2-FSK)
- Fine Offset WH25 / WH25A / WH32B weather sensor (Protocol 205, 868.35 MHz 2-FSK)

Protocol 0 is an optional generic, heuristic fallback. It is disabled by default because it can misclassify noisy or incompletely recognized frames.

For new 433.92 MHz gateways, protocols 0.1, 3, 32.1, and 41 are enabled by default. For new 868.35 MHz gateways, protocols 125, 204, and 205 are enabled by default. Protocol 0 and Weather 0.4 remain opt-in. Supported sender roles can create event entities or weather sensor entities after approval.

## Requirements

- Home Assistant 2026.12.0 or newer with custom-integration support
- One ESP32 per configured RF gateway
- A CC1101 module wired for SPI; the 868 example is dedicated to 2-FSK packet reception
- ESPHome with native API connectivity
- The supplied local `signalduino_ms` external component

The integration receives data over the ESPHome native API event `esphome.signalduino_ms`. MQTT is not required.

When a native event includes the Home Assistant device ID of its ESPHome sender, the HA SignalDuino gateway service device is linked to that ESPHome device with a registry `via_device_id`. The two devices remain separate. If the ESPHome device is unavailable or cannot be verified, the gateway continues to work without the link.

## Installation

### HACS

HA SignalDuino is structured for installation through HACS.

1. Open HACS in Home Assistant.
2. Select the menu in the upper-right corner and choose **Custom repositories**.
3. Enter `https://github.com/sepo83/ha_signalduino` as the repository.
4. Select **Integration** as the category and add the repository.
5. Search for **HA SignalDuino** and download it.
6. Restart Home Assistant.

HACS uses published GitHub releases when available. After updates, review the release notes before flashing ESPHome firmware; integration-only updates do not require an ESP flash while the existing event contract remains supported.

[Open HA SignalDuino in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=sepo83&repository=ha_signalduino&category=integration)

### Manual installation

Copy the complete `ha_signalduino` directory into Home Assistant's custom components directory:

```text
/config/custom_components/ha_signalduino
```

Restart Home Assistant after installation or an update. This is a custom integration and is not included in Home Assistant Core.

### Fresh-install boundary

HA SignalDuino supports the current version-4 config-entry and options format. Complete 0.3.x version-2 entries and 0.4.x version-3 entries are migrated selectively: entries retaining the exact former default whitelist gain the newly default-enabled protocols, while customized whitelists remain unchanged. Home Assistant rejects unsupported older versions, incomplete options, and legacy device records instead of attempting destructive normalization.

If you have an unsupported older installation, remove and recreate the config entry, then relearn and approve its senders. Export any names or area assignments you want to retain before doing so. The radio captures and gateway configuration are not a replacement for persisted Home Assistant options.

### Integration and ESPHome compatibility

The event exchange has an independent major contract version. Current example YAML files emit `signalduino_contract_version: 1`; this is separate from the ESPHome release and ESPHome device version. The 433 MHz `signalduino_ms` C++ formatter additionally embeds `CV=1` in its `MS` payload, so HA SignalDuino can identify the actually compiled serializer rather than only the copied YAML.

Updating HA SignalDuino does **not require an ESP flash while the existing event contract remains supported**. Gateways flashed before version reporting continue to work as `legacy_compatible`. An explicitly unsupported future contract is rejected before decoding and exposed in the gateway receive-status diagnostics. Adding the version fields to an older device therefore improves diagnostics but is not required merely to receive an integration-only update.

Contract-breaking YAML or C++ changes must be documented as such and require a deliberate ESPHome reflash. See [ESPHome compatibility](docs/ESPHOME.md#event-contract).

## Configure the ESPHome gateway

Use one of the supplied examples:

- [433.92 MHz gateway](esphome/signalduino_rx_433.yaml)
- [868.35 MHz gateway](esphome/signalduino_rx_868.yaml)

Both files are complete standalone examples intended for copying into ESPHome Device Builder. The 868.35 MHz example is a dedicated Fine Offset WH24/WH65 2-FSK FIFO receiver and does not simultaneously receive ASK/OOK senders. Review the board, GPIO pins, radio frequency, source ID, external-component path, and fixed secret names before building firmware.

Create an ignored `esphome/secrets.yaml` with your Wi-Fi credentials and gateway-specific API encryption keys. The examples use `rf_gateway_433_api_encryption_key` and `rf_gateway_868_api_encryption_key`. Then install the node through ESPHome and confirm that it connects to Home Assistant.

For wiring, substitutions, secrets, tuning, and validation commands, see [ESPHome setup](docs/ESPHOME.md).

## Wire the CC1101 to the ESP32

Typical CC1101 868 MHz module pinout (hosted by the original author):

[![Typical CC1101 868 MHz module pinout](https://www.studiopieters.nl/wp-content/themes/studio-pieters/assets/images/cc1101-pinout-front.svg?v=1797614654)](https://www.studiopieters.nl/cc1101-868mhz-spi-rf-module-complete-guide/)

Image source: [Studiopieters — CC1101 868 MHz SPI RF Module: Complete Guide](https://www.studiopieters.nl/cc1101-868mhz-spi-rf-module-complete-guide/). Verify the labels on your own module revision before wiring.

The supplied `esp32dev` configurations use this wiring:

| CC1101 pin | 433.92 MHz example | 868.35 MHz example | Notes |
| --- | --- | --- | --- |
| VCC | 3.3 V | 3.3 V | Power supply |
| GND | GND | GND | Common ground |
| SCK | GPIO18 | GPIO18 | SPI clock |
| MISO / SO | GPIO19 | GPIO19 | SPI data from CC1101 |
| MOSI / SI | GPIO23 | GPIO23 | SPI data to CC1101 |
| CSN | GPIO5 | GPIO5 | SPI chip select |
| GDO0 | GPIO16 | GPIO16 | On 433 MHz this is the TX output; on 868 MHz this is the packet/FIFO interrupt |
| GDO2 | GPIO17 | Not connected | On 433 MHz this is the asynchronous RX data input |

GDO0 is intentionally wired to **GPIO16 in both examples**. For the 868 MHz example, connect **CC1101 GDO0 to ESP32 GPIO16** and leave GDO2 unconnected. Never connect GDO2 as an alternative for the 868 packet-mode interrupt. The 433 MHz example uses GDO0 on GPIO16 for TX and GDO2 on GPIO17 for RX.

The packet receiver could use another interrupt-capable GPIO, but `gdo0_pin` and the physical wiring must always be changed together.

Power the CC1101 with **3.3 V only** and do not connect 5 V logic signals to it. Board labels such as D5 or D8 are not consistent across ESP32 boards, so verify the actual GPIO number against your board revision.

GPIO5 is a classic ESP32 strapping pin. If the board does not boot with the module connected, first check the CSN wiring and its level during boot. See [ESPHome setup](docs/ESPHOME.md) before changing pins or receiver timing.

## Add the gateway to Home Assistant

1. Open **Settings → Devices & services**.
2. Select **Add integration** and search for **HA SignalDuino**.
3. Enter the exact `signalduino_source_id` used by the ESPHome node.
4. Select the gateway frequency and receive/transmit capabilities.
5. Finish the config flow.

A unique source ID identifies each gateway. Two gateways can receive the same sender address without merging their Home Assistant devices; their identities remain gateway-scoped.

## Select protocols

Open the integration's **Configure** dialog and choose the protocols that the gateway should decode. Only protocols compatible with the configured gateway frequency are selectable; for example, a 433.92 MHz gateway does not offer the 868.35 MHz Fine Offset FSK protocols.

Keep the list as narrow as practical. Enable Protocol 0 only when you intentionally need heuristic discovery of unsupported doorbells or raw frames.

## Learn and approve a sender

1. Start **Learning mode** with the integration's switch.
2. Select the desired learning duration in the integration options.
3. Operate the radio sender once while learning is active.
4. Review the pending candidate in the integration **Configure** dialog.
5. Enter a display name, select an available role, and optionally choose an area.
6. Approve the candidate.

Unknown senders are ignored outside the learning window. Pending candidates do not create events or sensors and are not active Home Assistant devices until explicitly approved.

Weather protocols normally determine their sensor role automatically, but approval is still required. Doorbells, buttons, and remotes may require a manual role selection.

After approval, radio transmissions create events or update weather entities according to the selected protocol and role.

## Remove or relearn a sender

Open **Settings → Devices & services → Devices**, select the approved sender, and use the device **Delete** action. The integration removes its approval and cached state. The sender can then be learned again when learning mode is active.

Gateway service devices cannot be removed through this sender-removal path.

## Diagnostics

Every gateway provides:

- learning controls and a remaining-time sensor;
- estimated RF reception quality;
- latest reception status and error information;
- a gateway activity event entity.

RF quality is a structural estimate based on pattern, sync, pulse, and overflow information. It is not a direct RSSI measurement.

If a message is not decoded, check:

1. the event's `source_id` matches the config entry;
2. the gateway frequency matches the ESPHome configuration;
3. the protocol is enabled in the integration options;
4. the real capture contains enough pulses and a compatible sync/clock pattern;
5. the sender is approved after learning.

## Security and RF limitations

Radio payloads do not authenticate a transmitter. Two devices using the same protocol and address are indistinguishable at the RF payload level. Enable learning only briefly and approve candidates in a controlled environment.

The integration contains no predefined sender addresses or approvals. Device-specific addresses are stored only after user confirmation.

Current limitations:

- reception supports `MS` and `MN`; `MU` and `MC` are modelled but not active;
- Protocol 0 is heuristic and can produce incorrect classifications;
- cross-gateway deduplication is intentionally disabled;
- ESPHome transmit hardware is exposed, but Home Assistant has no protocol encoder or transmit command path;
- the C++ formatter is protocol-neutral and not a complete state-for-state port of SIGNALduino firmware internals.

See the [backlog](docs/BACKLOG.md) for open long-term work and [development status](docs/DEVELOPMENT.md#current-validation-status) for the current baseline.

## Troubleshooting

### No Home Assistant events

Confirm that the ESPHome node is connected to Home Assistant and that the API event is emitted. Compare `source_id` values before investigating protocol decoding.

### `SP=-1`

ESPHome found a stable clock but no accepted sync pattern. Known protocols may reject this capture. Do not enable Protocol 0 globally merely to remove this warning; it is a heuristic fallback.

### Frequency mismatch

Make the ESPHome CC1101 frequency, emitted `gateway_frequency_hz`, and Home Assistant config-entry frequency agree. The integration records the mismatch and continues using the configured frequency.

### Sender works but no entity appears

Unknown senders need an active learning window and explicit approval. Also verify that the protocol is enabled and that the sender's role supports the entity type you expect.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [ESPHome gateway setup](docs/ESPHOME.md)
- [Message formats](docs/MESSAGE_FORMATS.md)
- [Adding protocols](docs/PROTOCOLS.md)
- [Multiple gateways](docs/MULTI_GATEWAY.md)
- [Testing](docs/TESTING.md)
- [Development guide](docs/DEVELOPMENT.md)
- [Long-term backlog](docs/BACKLOG.md)

## Support

- Report reproducible issues in the [GitHub issue tracker](https://github.com/sepo83/ha_signalduino/issues).
- Include the Home Assistant version, integration version, ESPHome version, gateway frequency, and redacted diagnostics.
- Do not post Wi-Fi credentials, API keys, raw sender addresses, commands, or unredacted RF payloads.
- See the [changelog](CHANGELOG.md) before updating, especially when a release announces an ESPHome contract or C++ component major change.

## License and attribution

HA SignalDuino is licensed under the GNU General Public License, version 3 or later (`GPL-3.0-or-later`). See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The `ha_signalduino` identifier is retained for domain, package, event, config-entry, and device-registry compatibility.

Protocol definitions, wire formats, and decoding behavior are derived from the GPL-licensed Ralf9/RFFHEM and SIGNALduino projects. Their authors and source locations are credited in the third-party notices.

## References

- [SIGNALDuino firmware](https://github.com/Ralf9/SIGNALDuino/tree/dev-r422_cc1101)
- [RFFHEM SIGNALduino module](https://github.com/Ralf9/RFFHEM/blob/master/FHEM/00_SIGNALduino.pm)
- [RFFHEM protocol definitions](https://github.com/Ralf9/RFFHEM/blob/master/FHEM/lib/signalduino_protocols.pm)