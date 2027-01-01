# ESPHome Gateway

This document describes the ESPHome side of **HA SignalDuino** (`ha_signalduino`): hardware setup, configuration selection, event formatting, secrets, and validation. Protocol decoding and Home Assistant device creation deliberately remain outside ESPHome; see [ARCHITECTURE.md](ARCHITECTURE.md).

## Supported gateway model

One Home Assistant config entry represents one ESPHome RF gateway. The examples target:

| File | Source ID | Frequency | Typical receiver |
| --- | --- | --- | --- |
| `esphome/signalduino_rx_433.yaml` | `rf-gateway-433` | 433.92 MHz | 433 MHz ASK/OOK devices |
| `esphome/signalduino_rx_868.yaml` | `rf-gateway-868` | 868.35 MHz | Fine Offset WH24/WH65 2-FSK devices (dedicated RX) |

Both files are complete standalone examples for the ESPHome Device Builder. Copy and customize one file when adding another gateway. Every physical or independently managed radio path needs its own unique `signalduino_source_id` and matching Home Assistant config entry.

See [MULTI_GATEWAY.md](MULTI_GATEWAY.md) for routing and isolation behavior.

## Prerequisites

The supplied configuration expects:

- ESP32 development board supported as `esp32dev`;
- CC1101 module;
- ESP-IDF framework through ESPHome;
- Home Assistant with native ESPHome API connectivity;
- matching Wi-Fi and API encryption secrets;
- local copy of `esphome/components/signalduino_ms`.

The CC1101 must support the selected frequency. The 433 MHz example uses ASK/OOK asynchronous reception, while the dedicated 868 MHz example uses 2-FSK packet reception and requires a suitable 868 MHz antenna.

## Wiring

A typical 8-pin CC1101 868 MHz module can look like this (image hosted by the original author):

[![Typical CC1101 868 MHz module pinout](https://www.studiopieters.nl/wp-content/themes/studio-pieters/assets/images/cc1101-pinout-front.svg?v=1797614654)](https://www.studiopieters.nl/cc1101-868mhz-spi-rf-module-complete-guide/)

Image source and detailed pin reference: [Studiopieters — CC1101 868 MHz SPI RF Module: Pinout, ESP32 Wiring, Code](https://www.studiopieters.nl/cc1101-868mhz-spi-rf-module-complete-guide/). Header labels and GDO assignments vary between module revisions; compare the physical silkscreen with your module datasheet before wiring.

The supplied configurations use these GPIOs. Do not mix the 433 MHz and 868 MHz GDO wiring:

| CC1101 signal | 433.92 MHz example | 868.35 MHz example | Purpose |
| --- | --- | --- | --- |
| SCK | GPIO18 | GPIO18 | SPI clock |
| MOSI / SI | GPIO23 | GPIO23 | SPI data to CC1101 |
| MISO / SO | GPIO19 | GPIO19 | SPI data from CC1101 |
| CSN | GPIO5 | GPIO5 | SPI chip select |
| GDO0 | GPIO16 | GPIO16 | 433 MHz TX output; 868 MHz packet/FIFO interrupt |
| GDO2 | GPIO17 | Not connected | 433 MHz asynchronous RX input; unused in packet mode |
| VCC | 3.3 V | 3.3 V | Power |
| GND | GND | GND | Common ground |

For `signalduino_rx_868.yaml`, wire **CC1101 GDO0 to ESP32 GPIO16** and leave GDO2 unconnected. For `signalduino_rx_433.yaml`, wire **GDO0 to GPIO16 for TX** and **GDO2 to GPIO17 for RX**. This keeps GDO0 on GPIO16 in both examples while retaining the additional GDO2 receive input needed by the 433 MHz asynchronous receiver.

The packet receiver could use another interrupt-capable GPIO, but `gdo0_pin` and the physical wiring must always be changed together.

GPIO5 is a classic ESP32 strapping pin. If the board does not boot reliably with the module attached, inspect the CSN wiring and boot pin level before changing software.

Board header labels are not standardized. Verify GPIO numbers against the board schematic or silkscreen. Use only 3.3 V logic and do not connect a 5 V signal to the CC1101.

## Configuration structure

### Complete frequency examples

Each example configures:

- ESP32 and ESP-IDF;
- API, Wi-Fi, OTA, logger, and diagnostic sensors;
- SPI;
- CC1101 frequency and modulation;
- receive paths for both examples; transmission only in the 433.92 MHz example;
- the local `signalduino_ms` formatter component only in the 433.92 MHz example;
- the native Home Assistant event;
- experimental ESPHome `radio_frequency` entities in the 433.92 MHz example.

The 433.92 MHz radio starts in receive mode on boot. Its transmitter switches the CC1101 to TX and returns it to RX when transmission completes. The 868.35 MHz example is a dedicated packet-mode receiver and has no Home Assistant runtime TX path.

The substitutions define:

```yaml
node_name: rf-gateway-433
friendly_name: RF Gateway 433
signalduino_source_id: rf-gateway-433
signalduino_frequency: 433.92MHz
signalduino_frequency_hz: "433920000"
```

Keep `signalduino_frequency` and `signalduino_frequency_hz` consistent. The human-readable ESPHome value configures the CC1101; the integer Hertz value is sent with each Home Assistant event.

### ESPHome Device Builder

Copy the complete content of `signalduino_rx_433.yaml` or `signalduino_rx_868.yaml` into the node configuration in Home Assistant's ESPHome Device Builder. Keep `components/signalduino_ms/` in the installed integration directory.

The complete examples use the absolute component path:

```yaml
external_components:
  - source:
      type: local
      path: /config/custom_components/ha_signalduino/esphome/components
```

This lets the copied node file remain self-contained while component updates arrive with the integration. Adapt the external-component path if the integration is installed elsewhere. Secret names can be changed directly in the copied YAML. The examples use gateway-specific fixed API secret names so 433 MHz and 868 MHz gateways cannot accidentally share an API key.

## Required secrets

Create an ignored `esphome/secrets.yaml` with:

```yaml
wifi_ssid: "your-wifi-name"
wifi_password: "your-wifi-password"
rf_gateway_433_api_encryption_key: "433-gateway-base64-api-key"
rf_gateway_868_api_encryption_key: "868-gateway-base64-api-key"
```

For test-only configuration validation, use placeholder values such as those documented in [DEVELOPMENT.md](DEVELOPMENT.md). Never commit real credentials, generated secrets, or device-specific keys.

The 433 and 868 nodes may be deployed from separate ESPHome project directories with separate secret files. Their Wi-Fi credentials can be shared, but the Home Assistant API encryption key and `source_id` configuration should be managed per node.

## Event contract

The base configuration emits `esphome.signalduino_ms` through:

```yaml
source_id: ${signalduino_source_id}
message_type: !lambda return x.substr(0, 2);
message: !lambda return x;
gateway_frequency_hz: ${signalduino_frequency_hz}
signalduino_contract_version: 1
```

`source_id`, `message_type`, `message`, and `gateway_frequency_hz` provide complete routing and metadata. `source_id` must exactly match the config entry. A frequency mismatch is diagnosed but processing continues with the config-entry frequency.

`signalduino_contract_version` identifies the major version of the HA SignalDuino event contract independently of ESPHome release and firmware builds. Current YAML emits version 1. Home Assistant continues accepting older, unversioned nodes as `legacy_compatible`, accepts the current version, and rejects unsupported reported versions before decoding. A newly added optional field is not a major contract change; changing meaning, removing fields, or changing serialization requires a reviewed major-version decision.

The message payload currently begins with `MS`. The 433 MHz pulse formatter emits the `MS` message payload. The dedicated 868 MHz packet receiver emits `MN`, containing already aligned hexadecimal FIFO bytes. `MU` and `MC` are modelled in Python but are not accepted by the active reception pipeline.

## `signalduino_ms` formatter

The local external component listens to `remote_receiver` raw timings and returns `false` from the listener callback, allowing other receiver listeners to continue observing the capture.

Its current processing rules are:

- discard pulses below 90 µs;
- retain up to 254 pulses;
- mark captures exceeding 254 pulses with overflow `O`;
- allow at most eight pulse patterns;
- require at least 40 retained pulses and two patterns;
- group durations within a 20% threshold while keeping pulse signs separate;
- detect the shortest frequent positive pulse as the clock candidate;
- detect a negative sync pattern using SIGNALduino-style duration and occurrence constraints;
- emit `CP` and `SP` pattern indices in the serialized message;
- emit its independently versioned `CV=1` serializer marker;
- emit `SP=-1` when a stable clock exists but no acceptable sync was detected.

A serialized result has the general form:

```text
MS;P0=300;P1=-9300;P2=900;P3=-300;D=...;CP=0;SP=1;CV=1;O;
```

Interpretation of `D`, protocol timing, stable device identity, payloads, learning, and Home Assistant entities belongs to Python. ESPHome only normalizes the pulse stream.

The shared Python fixtures in `tests/fixtures/signalduino_messages.json` define serialized contract cases. They are currently consumed by Python parser tests; there is no host-side C++ fixture runner yet.

The fixture file's version is linked to `SIGNALDUINO_CONTRACT_VERSION`, and tests verify that both checked-in YAML examples emit that same contract major version. The fixtures' `CV` marker is linked to the independent C++ `COMPONENT_VERSION`, so formatter drift can be rejected at runtime without confusing it with the YAML envelope contract.

## Receiver tuning

The base package intentionally uses:

```yaml
tolerance: 25%
filter: 80us
idle: 10ms
```

Raw receiver dumps are not enabled by default because they expose complete RF captures. Add `dump: raw` and lower log levels only temporarily during controlled local commissioning, then remove the diagnostic setting before normal operation.

Formatted `HA SignalDuino: MS;...` and `HA SignalDuino: MN;D=...;` messages are emitted at `DEBUG` level by the 433 MHz formatter and 868 MHz packet action respectively. Set the ESPHome logger to `DEBUG` to inspect the serialized parser input; restore `INFO` afterward because the full frame can contain stable sender addresses and command bits.

These values are a starting point, not universal protocol guarantees:

- `filter` must stay low enough to retain short valid pulses;
- `idle` determines when a burst is considered complete;
- `tolerance` is the ESPHome receiver tolerance and is separate from protocol tolerances in the Python registry;

Compare a real capture with the expected protocol definition before changing timing limits. Do not tune the formatter to accept unrelated noise as a valid sync.

## Commissioning

1. Copy the complete 433 or 868 example and customize its substitutions and fixed secret names.
2. Verify board pins and CC1101 supply voltage.
3. Create the local, ignored secrets file.
4. Validate the ESPHome configuration.
5. Install the generated firmware using the normal ESPHome workflow.
6. Confirm the node connects through the native API.
7. Verify the configured Home Assistant gateway entry uses the same `source_id` and frequency.
8. Transmit a known sender and inspect the `HA SignalDuino:` debug log.
9. Confirm the event reaches Home Assistant and that the intended protocol is enabled.
10. Enable learning temporarily and approve the candidate explicitly.

An event that is visible in ESPHome raw logs but has no Home Assistant device may be expected: unknown senders are ignored outside learning, disabled protocols are filtered, and unapproved candidates cannot create entities.

## Validation commands

Run from the integration root:

```sh
esphome config esphome/signalduino_rx_433.yaml
esphome config esphome/signalduino_rx_868.yaml
```

For firmware builds:

```sh
esphome compile esphome/signalduino_rx_433.yaml
esphome compile esphome/signalduino_rx_868.yaml
```

Create temporary secrets before these commands and remove them afterward. See [DEVELOPMENT.md](DEVELOPMENT.md) for the test placeholders and cleanup instruction.

## Transmit boundary

The sample exposes `remote_transmitter` and switches the CC1101 into TX during ESPHome transmissions. The `GatewayConfig` model records `gateway_can_transmit`, but the Home Assistant integration currently provides no runtime transmit command or protocol encoder. Enabling the capability does not itself make a sender controllable from Home Assistant.

## Troubleshooting

### No formatted message

Check raw receiver activity, wiring, frequency, modulation, antenna, supply, and `filter`. The formatter intentionally drops captures below 40 retained pulses or without a usable frequent positive clock.

### `SP=-1`

A burst may still be forwarded after a stable clock is found without a qualifying sync. Known registered protocols generally require usable framing; protocol 0 is the only optional heuristic fallback and is disabled by default.

### Messages reach another gateway entry

Compare `signalduino_source_id` with Home Assistant `source_id`. Routing is source-based, before protocol decoding.

### Frequency mismatch diagnostic

Make the example frequency, `signalduino_frequency_hz`, CC1101 tuning, and config-entry frequency agree. Processing is non-fatal, but a mismatch usually indicates configuration drift.

### ESP32 boot failure on GPIO5

GPIO5 participates in ESP32 boot strapping. Inspect CSN state and the module behavior during reset, and relocate CSN only after validating the alternative pin against the board.

## Security and RF limitations

RF addresses and commands are not authenticated. Two transmitters using the same protocol and address are indistinguishable from a payload perspective. Learning mode should be enabled only briefly in a controlled environment, and every candidate must be reviewed manually.

Use encrypted native API communication. Keep Wi-Fi credentials, API keys, and generated node secrets out of source control and documentation examples.
