"""Learning-mode remaining-time sensor for SignalDuino."""

from __future__ import annotations

from datetime import timedelta
from math import ceil
from time import monotonic

from homeassistant.components import persistent_notification
from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from .const import CONF_SOURCE_ID, DOMAIN
from .notifications import notify_learning_ended


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the learning remaining-time sensor."""
    async_add_entities([LearningTimeRemainingSensor(hass, entry)])


class LearningTimeRemainingSensor(SensorEntity):
    """Expose the remaining seconds of the bounded learning window."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_display_precision = 0

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_learning_time_remaining"
        self._attr_name = "Learning time remaining"
        self._attr_icon = "mdi:timer-sand"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"gateway_{entry.data[CONF_SOURCE_ID]}")},
            name=f"SignalDuino {entry.data[CONF_SOURCE_ID]}",
            manufacturer="SignalDuino",
            model="ESPHome RF gateway",
        )
        self._unsub_timer = None

    @property
    def native_value(self) -> int:
        """Return rounded-up remaining learning seconds."""
        runtime = self.hass.data[DOMAIN][self._entry.entry_id]
        learning_until = float(runtime.get("learning_until", 0.0))
        return max(0, ceil(learning_until - monotonic()))

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        runtime = self.hass.data[DOMAIN][self._entry.entry_id]
        listeners = runtime.setdefault("learning_listeners", set())
        listeners.add(self._learning_changed)
        self._unsub_timer = async_track_time_interval(
            self.hass,
            self._update_remaining_time,
            timedelta(seconds=1),
        )

    async def async_will_remove_from_hass(self) -> None:
        runtime = self.hass.data[DOMAIN][self._entry.entry_id]
        runtime.setdefault("learning_listeners", set()).discard(
            self._learning_changed
        )
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None
        await super().async_will_remove_from_hass()

    @callback
    def _learning_changed(self) -> None:
        self.async_write_ha_state()

    @callback
    def _update_remaining_time(self, now=None) -> None:
        runtime = self.hass.data[DOMAIN][self._entry.entry_id]
        learning_until = float(runtime.get("learning_until", 0.0))
        if learning_until > 0.0 and learning_until <= monotonic():
            runtime["learning_until"] = 0.0
            persistent_notification.async_dismiss(
                self.hass,
                f"{DOMAIN}_{self._entry.entry_id}_learning",
            )
            notify_learning_ended(self.hass, self._entry.entry_id)
            for listener in tuple(runtime.setdefault("learning_listeners", set())):
                listener()
        self.async_write_ha_state()
