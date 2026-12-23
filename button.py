"""Gateway controls for the temporary device-learning window."""

from __future__ import annotations

from time import monotonic

from homeassistant.components import persistent_notification
from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_LEARNING_DURATION, CONF_SOURCE_ID, DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the two learning-mode buttons for the RF gateway."""
    async_add_entities(
        [
            LearningModeButton(hass, entry, start=True),
            LearningModeButton(hass, entry, start=False),
        ]
    )


class LearningModeButton(ButtonEntity):
    """Start or stop the gateway's timed sender-learning window."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, *, start: bool) -> None:
        self.hass = hass
        self._entry = entry
        self._start = start
        action = "start" if start else "stop"
        self._attr_unique_id = f"{entry.entry_id}_learning_{action}"
        self._attr_name = "Start learning" if start else "Stop learning"
        self._attr_icon = "mdi:account-search" if start else "mdi:account-cancel"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{entry.data[CONF_SOURCE_ID]}")},
            name=f"SignalDuino {entry.data[CONF_SOURCE_ID]}",
            manufacturer="SignalDuino",
            model="ESPHome RF gateway",
        )

    async def async_press(self) -> None:
        """Toggle the bounded learning window and notify the user."""
        runtime = self.hass.data[DOMAIN][self._entry.entry_id]
        notification_id = f"{DOMAIN}_{self._entry.entry_id}_learning"
        if self._start:
            duration = int(self._entry.options[CONF_LEARNING_DURATION])
            runtime["learning_until"] = monotonic() + duration
            for listener in tuple(runtime.setdefault("learning_listeners", set())):
                listener()
            persistent_notification.async_create(
                self.hass,
                f"New SignalDuino senders can be learned for {duration} seconds. "
                "They will not trigger events until you confirm them in the "
                "integration options.",
                title="SignalDuino learning mode started",
                notification_id=notification_id,
            )
            return

        runtime["learning_until"] = 0.0
        for listener in tuple(runtime.setdefault("learning_listeners", set())):
            listener()
        persistent_notification.async_dismiss(self.hass, notification_id)