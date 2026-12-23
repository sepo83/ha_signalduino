"""User-visible notifications for SignalDuino learning activities."""

from __future__ import annotations

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant

from .const import DOMAIN


def candidate_notification_id(entry_id: str, device_key: str) -> str:
    return f"{DOMAIN}_{entry_id}_candidate_{device_key}"


def notify_candidate(
    hass: HomeAssistant,
    entry_id: str,
    device_key: str,
    protocol_id: str,
    address: str,
    encoding: str,
    command: str,
) -> None:
    persistent_notification.async_create(
        hass,
        f"Sensor erkannt — Protokoll {protocol_id} / {encoding}.\n"
        f"Adresse: {address}\nTaste: {command}\n\n"
        "Bitte die Integration öffnen und den Sender bestätigen oder ablehnen.",
        title="SignalDuino: Neuer Sender erkannt",
        notification_id=candidate_notification_id(entry_id, device_key),
    )


def notify_approved(
    hass: HomeAssistant,
    entry_id: str,
    device_key: str,
    name: str,
    role: str,
) -> None:
    persistent_notification.async_dismiss(
        hass,
        candidate_notification_id(entry_id, device_key),
    )
    persistent_notification.async_create(
        hass,
        f"Sensor {name} wurde als {role} freigegeben.",
        title="SignalDuino: Sender freigegeben",
        notification_id=f"{DOMAIN}_{entry_id}_approved_{device_key}",
    )


def notify_rejected(
    hass: HomeAssistant,
    entry_id: str,
    device_key: str,
) -> None:
    persistent_notification.async_dismiss(
        hass,
        candidate_notification_id(entry_id, device_key),
    )
    persistent_notification.async_create(
        hass,
        "Der erkannte Sender wurde abgelehnt und wird nicht freigegeben.",
        title="SignalDuino: Sender abgelehnt",
        notification_id=f"{DOMAIN}_{entry_id}_rejected_{device_key}",
    )


def notify_learning_ended(hass: HomeAssistant, entry_id: str) -> None:
    persistent_notification.async_create(
        hass,
        "Der Anlernmodus wurde beendet.",
        title="SignalDuino: Anlernmodus beendet",
        notification_id=f"{DOMAIN}_{entry_id}_learning_ended",
    )
