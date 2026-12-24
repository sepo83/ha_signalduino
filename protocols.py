"""Supported SIGNALduino protocol metadata and initial device approvals."""

from __future__ import annotations

PROTOCOLS: dict[str, str] = {
    "0": "Generic doorbell / unknown frame",
    "0.1": "Auriol / Mebus weather sensor v2",
    "0.4": "Auriol Z31092 weather sensor v5",
    "3": "ITv1 / EV1527 / PT2262",
    "32.1": "FreeTec PE-6946 doorbell",
    "41": "Wireless doorbell (Elro / Kangtai / Unitec)",
}
DEFAULT_PROTOCOL_IDS = ("3", "32.1", "41")

LEARNING_DURATIONS: dict[int, str] = {
    30: "30 seconds",
    60: "1 minute",
    120: "2 minutes",
    300: "5 minutes",
}

DEVICE_ROLES: dict[str, str] = {
    "bell": "Doorbell",
    "button": "Button",
    "remote": "Remote control",
    "weather": "Weather sensor",
}

_PROTOCOLS_DE = {
    "0": "Generische Klingel / unbekannter Frame",
    "0.1": "Auriol-/Mebus-Wettersensor v2",
    "0.4": "Auriol Z31092 Wettersensor v5",
    "3": "ITv1 / EV1527 / PT2262",
    "32.1": "FreeTec PE-6946 Klingel",
    "41": "Funkklingel (Elro / Kangtai / Unitec)",
}
_ROLES_DE = {
    "bell": "Türklingel",
    "button": "Taster",
    "remote": "Fernbedienung",
    "weather": "Wettersensor",
}
_DURATIONS_DE = {
    30: "30 Sekunden",
    60: "1 Minute",
    120: "2 Minuten",
    300: "5 Minuten",
}


def protocol_id_for_encoding(encoding: str) -> str:
    """Map a decoder's encoding label to its SIGNALduino protocol ID."""
    if encoding in {"ev1527", "pt2262"}:
        return "3"
    if encoding == "doorbell32.1":
        return "32.1"
    if encoding == "doorbell41":
        return "41"
    if encoding == "weather0.1":
        return "0.1"
    if encoding == "weather0.4":
        return "0.4"
    return "0"


def format_frame_address(encoding: str, address: str) -> str:
    """Format EV1527 addresses as uppercase hexadecimal IDs."""
    if encoding == "ev1527":
        return f"{int(address, 2):05X}"
    return address


def learning_is_active(runtime: object, now: float) -> bool:
    """Return whether the timed learning window is currently active."""
    learning_until = (
        runtime.get("learning_until", 0.0)
        if isinstance(runtime, dict)
        else getattr(runtime, "learning_until", 0.0)
    )
    return isinstance(learning_until, (int, float)) and float(learning_until) > now


def protocol_name_for_id(protocol_id: str) -> str:
    """Return the user-facing name for a supported protocol ID."""
    return PROTOCOLS.get(protocol_id, f"Unknown protocol {protocol_id}")


def roles_for_encoding(encoding: str) -> dict[str, str]:
    """Return roles that make sense for a decoded frame encoding."""
    if encoding in {"weather0.1", "weather0.4"}:
        return {"weather": DEVICE_ROLES["weather"]}
    return {
        role: label for role, label in DEVICE_ROLES.items() if role != "weather"
    }


def localized_protocols(language: str) -> dict[str, str]:
    """Return protocol labels for the active Home Assistant language."""
    return _PROTOCOLS_DE if language.startswith("de") else PROTOCOLS


def localized_duration_labels(language: str) -> dict[int, str]:
    """Return learning duration labels for the active language."""
    return _DURATIONS_DE if language.startswith("de") else LEARNING_DURATIONS


def localized_device_roles(language: str) -> dict[str, str]:
    """Return device role labels for the active language."""
    return _ROLES_DE if language.startswith("de") else DEVICE_ROLES