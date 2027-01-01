# Multi-Gateway Operation

HA SignalDuino supports multiple ESPHome gateways in one Home Assistant installation. Each gateway is represented by exactly one config entry and owns its runtime state, options, diagnostics, learning mode, and approved devices.

## Gateway identity

`source_id` is the primary routing key. It must be unique across both the ESPHome gateway configuration and Home Assistant config entries.

Each config entry persists:

- `source_id`
- `gateway_frequency_hz`
- `gateway_can_receive`
- `gateway_can_transmit`

Current ESPHome examples include `source_id`, `message_type`, `message`, `gateway_frequency_hz`, and `signalduino_contract_version`. A config entry ignores an event whose `source_id` does not match before parsing its payload. The version field is optional for legacy firmware compatibility; unsupported reported contract majors are diagnosed and rejected before decoding.

The examples in `esphome/signalduino_rx_433.yaml` and `esphome/signalduino_rx_868.yaml` use separate source IDs, frequencies, and API encryption secret names. Both are standalone configurations, but use different receive paths: 433.92 MHz uses pulse timing and the `signalduino_ms` C++ component; 868.35 MHz uses CC1101 FIFO packets and emits `MN` directly.

## Frequency behavior

Gateway frequency describes a capability; it is not a global integration setting and is not a protocol whitelist.

When a frequency is configured, only protocols with a matching `known_freqs_hz` value are offered in the integration options or tried by the receiver. A 433.92 MHz gateway therefore cannot select Fine Offset 868.35 MHz protocols, and an 868.35 MHz gateway cannot select 433.92 MHz OOK/ASK protocols. New entries also receive defaults filtered for their configured frequency.

Existing custom entries retain their stored whitelist for schema compatibility. The options flow displays and preserves only selections compatible with the gateway frequency; submitting the form records that filtered selection. Persisted IDs and existing approved senders are not migrated or renamed.

A reported event frequency that differs from the config entry is recorded as `gateway_frequency_mismatch`. The configured gateway frequency is used when evaluating that message. Investigate mismatches before approving newly discovered devices because they usually indicate an ESPHome or config-entry configuration error.

## Per-gateway isolation

The following state belongs to one config entry:

- protocol whitelist
- learning window and pending candidates
- approved sender devices
- recent reception fingerprints
- decoded payload readings
- diagnostic state and listeners
- reload signature

A sender device uses the identifier:

```text
sender:<source_id>:<device_key>
```

Therefore, the same protocol/address observed by two gateways creates two distinct Home Assistant devices. Sender devices link to the gateway service device through `via_device`.

Recent-message deduplication is also gateway-scoped. Its fingerprint contains `source_id`, `message_type`, and the normalized message structure. Transient RSSI values are intentionally excluded. The current default window is 400 ms. This prevents repeated bursts from the same gateway from producing duplicate updates without suppressing a simultaneous reception by another gateway.

## Same or different source IDs

A correctly configured deployment uses one unique `source_id` per physical gateway. The config flow enforces uniqueness among integration config entries.

- Same physical gateway represented by two entries: reject duplicate `source_id` values.
- Different gateways using different source IDs: route and maintain their state independently.
- Different frequencies using distinct source IDs: expose and decode only protocols appropriate for each frequency independently.
- One ESPHome node exposing multiple radio channels: assign a distinct `source_id` per logical channel if the channels need independent state.

Multiple receivers must never be combined merely because they observe the same sender address. RF addresses are payload fields and do not authenticate the transmitter.

## Future cross-gateway deduplication

Cross-gateway deduplication is deliberately not part of the current receive pipeline. It must be introduced later as a separate, opt-in milestone rather than changing the existing gateway isolation semantics implicitly.

A future design should provide these minimum guarantees:

1. Correlation is explicit and user-configurable; it is never enabled solely because two gateways see matching addresses.
2. Gateway identity remains recorded for every reception, including the winning and contributing gateways.
3. The correlation window is bounded and uses monotonic receive time. It must tolerate small network and processing delays without merging unrelated transmissions sent far apart.
4. Correlation keys include protocol ID, canonical stable address, and a protocol-appropriate payload/command fingerprint. Mutable measurements or transient RSSI must not become sender identity.
5. A merged event suppresses only duplicate updates inside the configured window. It does not delete the separate per-gateway diagnostics or device relationships.
6. Ambiguous matches remain separate or are exposed for review. They must not be merged silently when protocol decoding or sender identity is uncertain.
7. The feature can be disabled without losing independently persisted gateway options or approved devices.

Potential implementation layers are:

- a receiver-level cross-gateway correlator between per-entry routing and final dispatch;
- a persistent, opt-in correlation policy per group of gateways;
- diagnostics describing all contributing gateway receptions;
- tests covering one transmitter heard by multiple gateways, different transmitters with the same address, frequency separation, event ordering, expiration, and disabling the correlator.

Until that milestone is implemented and documented as complete, consumers should treat receptions from different gateways as independent.
