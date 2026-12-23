"""Learning-mode switch for SignalDuino."""

from __future__ import annotations

from time import monotonic

from homeassistant.components import persistent_notification
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_LEARNING_DURATION, CONF_SOURCE_ID, DOMAIN
from .notifications import notify_learning_ended


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the learning-mode switch."""
    async_add_entities([LearningModeSwitch(hass, entry)])


class LearningModeSwitch(SwitchEntity):
    """Toggle the timed sender-learning window."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_learning_mode"
        self._attr_name = "Learning mode"
        self._attr_icon = "mdi:account-search"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{entry.data[CONF_SOURCE_ID]}")},
            name=f"SignalDuino {entry.data[CONF_SOURCE_ID]}",
            manufacturer="SignalDuino",
            model="ESPHome RF gateway",
        )

    @property
    def is_on(self) -> bool:
        runtime = self.hass.data[DOMAIN][self._entry.entry_id]
        learning_until = float(runtime.get("learning_until", 0.0))
        if learning_until <= monotonic():
            return False
        return True

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        runtime = self.hass.data[DOMAIN][self._entry.entry_id]
        runtime.setdefault("learning_listeners", set()).add(self._learning_changed)

    async def async_will_remove_from_hass(self) -> None:
        runtime = self.hass.data[DOMAIN][self._entry.entry_id]
        runtime.setdefault("learning_listeners", set()).discard(
            self._learning_changed
        )
        await super().async_will_remove_from_hass()

    @callback
    def _learning_changed(self) -> None:
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs) -> None:
        runtime = self.hass.data[DOMAIN][self._entry.entry_id]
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
            notification_id=f"{DOMAIN}_{self._entry.entry_id}_learning",
        )

    async def async_turn_off(self, **kwargs) -> None:
        runtime = self.hass.data[DOMAIN][self._entry.entry_id]
        runtime["learning_until"] = 0.0

        for listener in tuple(runtime.setdefault("learning_listeners", set())):
            listener()

        persistent_notification.async_dismiss(
            self.hass,
            f"{DOMAIN}_{self._entry.entry_id}_learning",
        )
        notify_learning_ended(self.hass, self._entry.entry_id)
