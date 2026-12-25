"""Pure helpers for approved and pending SignalDuino devices."""

from typing import Any
import json

try:
    from .const import CONF_APPROVED_DEVICES, CONF_PENDING_DEVICES
    from .models import DecodedFrame
except ImportError:  # pragma: no cover - direct unit-test imports
    from const import CONF_APPROVED_DEVICES, CONF_PENDING_DEVICES
    from models import DecodedFrame


def gateway_device_identifier(source_id: str, device_key: str) -> str:
    """Return a registry identifier unique within one gateway config entry."""
    return f"sender:{source_id}:{device_key}"


def gateway_service_device_identifier(source_id: str) -> str:
    """Return the registry identifier for a gateway service device."""
    return f"gateway_{source_id}"


def approve_pending_device(
    options: dict[str, Any],
    device_key: str,
    candidate: dict[str, Any],
    name: str,
    role: str,
    area_id: str | None,
) -> dict[str, Any]:
    """Move a pending sender into the approved device map."""
    updated = dict(options)
    pending = dict(updated.get(CONF_PENDING_DEVICES, {}))
    pending.pop(device_key, None)
    approved = dict(updated.get(CONF_APPROVED_DEVICES, {}))
    approved[device_key] = {
        **candidate,
        "name": name,
        "role": role,
        "area_id": area_id,
    }
    updated[CONF_PENDING_DEVICES] = pending
    updated[CONF_APPROVED_DEVICES] = approved
    return updated


def remove_approved_device(
    options: dict[str, Any], device_key: str
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Remove a sender from approved and pending state for clean relearning."""
    updated = dict(options)
    approved = dict(updated.get(CONF_APPROVED_DEVICES, {}))
    removed = approved.pop(device_key, None)
    pending = dict(updated.get(CONF_PENDING_DEVICES, {}))
    pending.pop(device_key, None)
    updated[CONF_APPROVED_DEVICES] = approved
    updated[CONF_PENDING_DEVICES] = pending
    return updated, removed


def removable_device_key(
    approved: dict[str, dict[str, Any]],
    identifiers: set[tuple[str, str]],
    domain: str,
    source_id: str | None = None,
) -> str | None:
    """Return an approved sender key from scoped or legacy identifiers."""
    for identifier_domain, identifier in identifiers:
        if identifier_domain != domain or identifier.startswith("gateway_"):
            continue
        if identifier in approved:
            return identifier
        if source_id is not None:
            for device_key in approved:
                if identifier == gateway_device_identifier(source_id, device_key):
                    return device_key
    return None


def matching_approved_device_key(
    approved: dict[str, dict[str, Any]],
    device_key: str,
    encoding: str,
    bits: str,
) -> str | None:
    """Return the matching key, including legacy weather sensor identities."""
    if device_key in approved:
        return device_key
    if encoding != "weather0.4":
        return None
    sensor_bits = bits[:8]
    for approved_key, device in approved.items():
        if device.get("encoding") != "weather0.4":
            continue
        old_address = str(device.get("address") or "")
        if old_address.startswith(f"P0.4#{sensor_bits}"):
            return approved_key
    return None


def approved_device_frame(device: dict[str, Any]) -> DecodedFrame:
    """Reconstruct the stable frame identity from persisted approved options."""
    encoding = str(device.get("encoding") or "unknown")
    protocol_id = device.get("protocol_id")
    if not protocol_id:
        try:
            from .protocols import protocol_id_for_encoding
        except ImportError:  # pragma: no cover - direct unit-test imports
            from protocols import protocol_id_for_encoding
        protocol_id = protocol_id_for_encoding(encoding)
    return DecodedFrame(
        protocol_id=str(protocol_id),
        bits=str(device.get("raw_bits") or ""),
        encoding=encoding,
        address=str(device.get("address") or ""),
        command=str(device.get("command") or ""),
    )


def platform_reload_signature(source_id: str, options: dict[str, Any]) -> tuple:
    """Return a canonical signature for options that recreate platforms."""
    return (
        source_id,
        tuple(sorted(str(item) for item in options.get("protocol_whitelist", []))),
        options.get("learning_duration"),
        json.dumps(
            options.get(CONF_APPROVED_DEVICES, {}),
            sort_keys=True,
            separators=(",", ":"),
        ),
    )
