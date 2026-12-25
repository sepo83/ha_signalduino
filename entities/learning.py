"""Learning-mode Home Assistant entities."""

from __future__ import annotations

from datetime import timedelta
from math import ceil
from time import monotonic

from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval

from ..const import CONF_LEARNING_DURATION, CONF_SOURCE_ID
from ..learning import expire_learning, start_learning, stop_learning
from ..notifications import fire_activity
from .device_info import gateway_device_info


class LearningModeSwitch(SwitchEntity):
    """Toggle the timed sender-learning window."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_learning_mode"
        self._attr_translation_key = "learning_mode"
        self._attr_icon = "mdi:account-search"
        self._attr_device_info = gateway_device_info(entry.data[CONF_SOURCE_ID])

    @property
    def is_on(self) -> bool:
        return self._entry.runtime_data.learning_until > monotonic()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._entry.runtime_data.learning_listeners.add(self._learning_changed)

    async def async_will_remove_from_hass(self) -> None:
        self._entry.runtime_data.learning_listeners.discard(self._learning_changed)
        await super().async_will_remove_from_hass()

    @callback
    def _learning_changed(self) -> None:
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs) -> None:
        duration = int(self._entry.options[CONF_LEARNING_DURATION])
        start_learning(self._entry.runtime_data, duration, monotonic())
        fire_activity(
            self.hass,
            self._entry.entry_id,
            "learning_started",
            duration=str(duration),
        )

    async def async_turn_off(self, **kwargs) -> None:
        if stop_learning(self._entry.runtime_data):
            fire_activity(
                self.hass,
                self._entry.entry_id,
                "learning_ended",
                reason="manual",
            )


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
        self._attr_translation_key = "learning_time_remaining"
        self._attr_icon = "mdi:timer-sand"
        self._attr_device_info = gateway_device_info(entry.data[CONF_SOURCE_ID])
        self._unsub_timer = None

    @property
    def native_value(self) -> int:
        return max(0, ceil(self._entry.runtime_data.learning_until - monotonic()))

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._entry.runtime_data.learning_listeners.add(self._learning_changed)
        self._unsub_timer = async_track_time_interval(
            self.hass, self._update_remaining_time, timedelta(seconds=1)
        )

    async def async_will_remove_from_hass(self) -> None:
        self._entry.runtime_data.learning_listeners.discard(self._learning_changed)
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None
        await super().async_will_remove_from_hass()

    @callback
    def _learning_changed(self) -> None:
        self.async_write_ha_state()

    @callback
    def _update_remaining_time(self, now=None) -> None:
        if expire_learning(self._entry.runtime_data, monotonic()):
            fire_activity(
                self.hass,
                self._entry.entry_id,
                "learning_ended",
                reason="timeout",
            )
        self.async_write_ha_state()
