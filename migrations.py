"""Current-schema validation for HA SignalDuino config entries."""

from __future__ import annotations

from typing import Any

from .const import (
    CONF_APPROVED_DEVICES,
    CONF_GATEWAY_CAN_RECEIVE,
    CONF_GATEWAY_CAN_TRANSMIT,
    CONF_GATEWAY_FREQUENCY_HZ,
    CONF_LEARNING_DURATION,
    CONF_OPTIONS_SCHEMA_VERSION,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    CONF_SOURCE_ID,
    OPTIONS_SCHEMA_VERSION,
    SUPPORTED_GATEWAY_FREQUENCIES_HZ,
)

_REQUIRED_DEVICE_FIELDS = {
    "protocol_id",
    "encoding",
    "address",
    "command",
    "raw_bits",
    "name",
    "role",
    "area_id",
}
_OPTIONS_SCHEMA_VERSION_2 = 2
_OPTIONS_SCHEMA_VERSION_3 = 3
_V030_DEFAULT_PROTOCOL_IDS = frozenset(
    {"0.1", "3", "32.1", "41", "204"}
)
_V040_DEFAULT_PROTOCOL_IDS = frozenset(
    {"0.1", "3", "32.1", "41", "125", "204"}
)


def gateway_data_matches_current_schema(data: dict[str, Any]) -> bool:
    """Return whether config-entry data matches the current gateway schema."""
    source_id = data.get(CONF_SOURCE_ID)
    frequency_hz = data.get(CONF_GATEWAY_FREQUENCY_HZ)
    return (
        isinstance(source_id, str)
        and bool(source_id.strip())
        and type(frequency_hz) is int
        and frequency_hz in SUPPORTED_GATEWAY_FREQUENCIES_HZ
        and type(data.get(CONF_GATEWAY_CAN_RECEIVE)) is bool
        and type(data.get(CONF_GATEWAY_CAN_TRANSMIT)) is bool
    )


def options_match_schema(options: dict[str, Any], schema_version: int) -> bool:
    """Return whether persisted options match a supported complete schema."""
    from .protocols import PROTOCOL_REGISTRY

    whitelist = options.get(CONF_PROTOCOL_WHITELIST)
    learning_duration = options.get(CONF_LEARNING_DURATION)
    if options.get(CONF_OPTIONS_SCHEMA_VERSION) != schema_version:
        return False
    if not isinstance(whitelist, list):
        return False
    if any(
        not isinstance(protocol_id, str) or protocol_id not in PROTOCOL_REGISTRY
        for protocol_id in whitelist
    ):
        return False
    if len(set(whitelist)) != len(whitelist):
        return False
    if type(learning_duration) is not int or learning_duration <= 0:
        return False
    return _valid_devices(options.get(CONF_PENDING_DEVICES)) and _valid_devices(
        options.get(CONF_APPROVED_DEVICES)
    )


def options_match_current_schema(options: dict[str, Any]) -> bool:
    """Return whether persisted options already match the current schema."""
    return options_match_schema(options, OPTIONS_SCHEMA_VERSION)


def migrate_options_from_v2(
    options: dict[str, Any], frequency_hz: int | None = None
) -> dict[str, Any] | None:
    """Upgrade complete v0.3 options while preserving custom whitelists."""
    if not options_match_schema(options, _OPTIONS_SCHEMA_VERSION_2):
        return None

    migrated = dict(options)
    whitelist = list(migrated[CONF_PROTOCOL_WHITELIST])
    if set(whitelist) == _V030_DEFAULT_PROTOCOL_IDS:
        from .protocols import default_protocol_ids_for_frequency

        whitelist = list(default_protocol_ids_for_frequency(frequency_hz))

    migrated[CONF_OPTIONS_SCHEMA_VERSION] = OPTIONS_SCHEMA_VERSION
    migrated[CONF_PROTOCOL_WHITELIST] = whitelist
    return migrated


def migrate_options_from_v3(
    options: dict[str, Any], frequency_hz: int | None = None
) -> dict[str, Any] | None:
    """Upgrade complete v0.4 options while preserving custom whitelists."""
    if not options_match_schema(options, _OPTIONS_SCHEMA_VERSION_3):
        return None

    migrated = dict(options)
    whitelist = list(migrated[CONF_PROTOCOL_WHITELIST])
    if set(whitelist) == _V040_DEFAULT_PROTOCOL_IDS:
        from .protocols import default_protocol_ids_for_frequency

        whitelist = list(default_protocol_ids_for_frequency(frequency_hz))

    migrated[CONF_OPTIONS_SCHEMA_VERSION] = OPTIONS_SCHEMA_VERSION
    migrated[CONF_PROTOCOL_WHITELIST] = whitelist
    return migrated


def _valid_devices(devices: Any) -> bool:
    """Validate canonical pending or approved device maps."""
    from .protocols import PROTOCOL_REGISTRY

    if not isinstance(devices, dict):
        return False
    for device_key, device in devices.items():
        if (
            not isinstance(device_key, str)
            or not isinstance(device, dict)
            or not _REQUIRED_DEVICE_FIELDS.issubset(device)
        ):
            return False

        protocol_id = device.get("protocol_id")
        encoding = device.get("encoding")
        address = device.get("address")
        spec = PROTOCOL_REGISTRY.get(protocol_id) if isinstance(protocol_id, str) else None
        if spec is None or not isinstance(encoding, str) or encoding not in spec.encodings:
            return False
        if not isinstance(address, str) or not address:
            return False
        if device_key != f"{encoding}_{address}":
            return False
        if not all(isinstance(device.get(field), str) for field in (
            "command",
            "raw_bits",
        )):
            return False
        if not all(
            value is None or isinstance(value, str)
            for value in (device.get("name"), device.get("role"), device.get("area_id"))
        ):
            return False
    return True
