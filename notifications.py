"""Notifications and activity events for HA SignalDuino learning."""

from __future__ import annotations

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .protocols import localized_protocols, protocol_name_for_id

ACTIVITY_EVENT = f"{DOMAIN}_activity"


def candidate_notification_id(entry_id: str, device_key: str) -> str:
    return f"{DOMAIN}_{entry_id}_candidate_{device_key}"


def fire_activity(
    hass: HomeAssistant,
    entry_id: str,
    activity: str,
    **details: str,
) -> None:
    """Publish a gateway activity for logbook and automations."""
    hass.bus.async_fire(
        ACTIVITY_EVENT,
        {"entry_id": entry_id, "activity": activity, **details},
    )


def notify_candidate(
    hass: HomeAssistant,
    entry_id: str,
    device_key: str,
    protocol_id: str,
    address: str,
    encoding: str,
    command: str,
) -> None:
    fire_activity(
        hass,
        entry_id,
        "sender_detected",
        sensor_id=device_key,
        protocol_id=protocol_id,
        protocol_name=protocol_name_for_id(protocol_id),
        address=address,
        encoding=encoding,
        command=command,
    )
    protocol_name = localized_protocols(hass.config.language).get(
        protocol_id, protocol_name_for_id(protocol_id)
    )
    if hass.config.language.startswith("de"):
        message = (
            f"Sender erkannt — Protokoll {protocol_id}: {protocol_name} / {encoding}.\n"
            f"Adresse: {address}\nCode: {command}\n\n"
            "Einstellungen → Geräte & Dienste → HA SignalDuino → Konfigurieren öffnen. "
            "Dort den Sender bestätigen oder ablehnen."
        )
        title = "HA SignalDuino: Neuer Sender erkannt"
    else:
        message = (
            f"Sender detected — protocol {protocol_id}: {protocol_name} / {encoding}.\n"
            f"Address: {address}\nCode: {command}\n\n"
            "Open Settings → Devices & services → HA SignalDuino → Configure. "
            "Then approve or reject the sender."
        )
        title = "HA SignalDuino: New sender detected"
    persistent_notification.async_create(
        hass,
        message,
        title=title,
        notification_id=candidate_notification_id(entry_id, device_key),
    )
