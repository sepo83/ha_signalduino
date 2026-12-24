"""Compatibility migrations for SignalDuino config entries."""

from __future__ import annotations

from typing import Any

try:
    from .const import (
        CONF_APPROVED_DEVICES,
        CONF_LEARNING_DURATION,
        CONF_OPTIONS_SCHEMA_VERSION,
        CONF_PENDING_DEVICES,
        CONF_PROTOCOL_WHITELIST,
        DEFAULT_LEARNING_DURATION,
        OPTIONS_SCHEMA_VERSION,
    )
    from .protocols import DEFAULT_PROTOCOL_IDS
except ImportError:  # pragma: no cover - direct unit-test imports
    from const import (
        CONF_APPROVED_DEVICES,
        CONF_LEARNING_DURATION,
        CONF_OPTIONS_SCHEMA_VERSION,
        CONF_PENDING_DEVICES,
        CONF_PROTOCOL_WHITELIST,
        DEFAULT_LEARNING_DURATION,
        OPTIONS_SCHEMA_VERSION,
    )
    from protocols import DEFAULT_PROTOCOL_IDS


def migrate_options_v1_to_v2(options: dict[str, Any]) -> dict[str, Any]:
    """Normalize the original flat options into the version 2 shape."""
    migrated = dict(options)
    migrated[CONF_OPTIONS_SCHEMA_VERSION] = OPTIONS_SCHEMA_VERSION

    whitelist = migrated.get(CONF_PROTOCOL_WHITELIST)
    migrated[CONF_PROTOCOL_WHITELIST] = (
        list(whitelist) if isinstance(whitelist, (list, tuple)) else list(DEFAULT_PROTOCOL_IDS)
    )

    duration = migrated.get(CONF_LEARNING_DURATION, DEFAULT_LEARNING_DURATION)
    try:
        migrated[CONF_LEARNING_DURATION] = int(duration)
    except (TypeError, ValueError):
        migrated[CONF_LEARNING_DURATION] = DEFAULT_LEARNING_DURATION

    migrated[CONF_PENDING_DEVICES] = _normalize_devices(
        migrated.get(CONF_PENDING_DEVICES)
    )
    migrated[CONF_APPROVED_DEVICES] = _normalize_devices(
        migrated.get(CONF_APPROVED_DEVICES)
    )
    return migrated


def _normalize_devices(devices: Any) -> dict[str, dict[str, Any]]:
    """Keep valid device maps and fill fields added by the typed models."""
    if not isinstance(devices, dict):
        return {}

    normalized: dict[str, dict[str, Any]] = {}
    for device_key, raw_device in devices.items():
        if not isinstance(raw_device, dict):
            continue
        device = dict(raw_device)
        device.setdefault("protocol_id", "0")
        device.setdefault("encoding", "unknown")
        device.setdefault("address", str(device_key))
        device.setdefault("command", "")
        device.setdefault("raw_bits", "")
        device.setdefault("name", None)
        device.setdefault("role", None)
        device.setdefault("area_id", None)
        normalized[str(device_key)] = device
    return normalized
