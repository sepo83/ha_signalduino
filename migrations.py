"""Current-schema validation for SignalDuino config entries."""

from __future__ import annotations

from typing import Any

from .const import (
    CONF_APPROVED_DEVICES,
    CONF_LEARNING_DURATION,
    CONF_OPTIONS_SCHEMA_VERSION,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    OPTIONS_SCHEMA_VERSION,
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


def options_match_current_schema(options: dict[str, Any]) -> bool:
    """Return whether persisted options already match the current schema."""
    if options.get(CONF_OPTIONS_SCHEMA_VERSION) != OPTIONS_SCHEMA_VERSION:
        return False
    if not isinstance(options.get(CONF_PROTOCOL_WHITELIST), list):
        return False
    if not isinstance(options.get(CONF_LEARNING_DURATION), int):
        return False
    return _valid_devices(options.get(CONF_PENDING_DEVICES)) and _valid_devices(
        options.get(CONF_APPROVED_DEVICES)
    )


def _valid_devices(devices: Any) -> bool:
    """Validate canonical pending or approved device maps."""
    if not isinstance(devices, dict):
        return False
    return all(
        isinstance(device_key, str)
        and isinstance(device, dict)
        and _REQUIRED_DEVICE_FIELDS.issubset(device)
        for device_key, device in devices.items()
    )
