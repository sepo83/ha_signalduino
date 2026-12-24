"""Learning-mode remaining-time sensor for SignalDuino."""

from __future__ import annotations

from datetime import timedelta
from math import ceil
from time import monotonic

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from .const import CONF_APPROVED_DEVICES, CONF_SOURCE_ID, DOMAIN
from .itv1 import Weather0_1Reading
from .notifications import fire_activity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up learning and decoded weather sensor entities."""
    entities: list[SensorEntity] = [LearningTimeRemainingSensor(hass, entry)]
    for device_key, device in entry.options.get(CONF_APPROVED_DEVICES, {}).items():
        if device.get("encoding") != "weather0.1":
            continue
        entities.extend(
            (
                Weather0_1Sensor(entry, device_key, device, "temperature"),
                Weather0_1Sensor(entry, device_key, device, "humidity"),
                Weather0_1Sensor(entry, device_key, device, "battery"),
            )
        )
    async_add_entities(entities)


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
            fire_activity(
                self.hass,
                self._entry.entry_id,
                "learning_ended",
                reason="timeout",
            )
        self.async_write_ha_state()


class Weather0_1Sensor(SensorEntity):
    """One decoded value from a protocol 0.1 weather sensor."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: ConfigEntry, device_key: str, device: dict, kind: str) -> None:
        self._entry_id = entry.entry_id
        self._device_key = device_key
        self._kind = kind
        self._reading: Weather0_1Reading | None = None
        self._attr_unique_id = f"{entry.entry_id}_{device_key}_{kind}"
        self._attr_name = {
            "temperature": "Temperature",
            "humidity": "Humidity",
            "battery": "Battery",
        }[kind]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_key)},
            name=device.get("name") or device.get("address") or device_key,
        )
        if kind == "temperature":
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
        elif kind == "humidity":
            self._attr_device_class = SensorDeviceClass.HUMIDITY
            self._attr_native_unit_of_measurement = PERCENTAGE
        else:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["ok", "low"]
            self._attr_state_class = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        runtime = self.hass.data[DOMAIN][self._entry_id]
        runtime.setdefault("weather_listeners", set()).add(self._update_reading)

    async def async_will_remove_from_hass(self) -> None:
        runtime = self.hass.data[DOMAIN][self._entry_id]
        runtime.setdefault("weather_listeners", set()).discard(self._update_reading)
        await super().async_will_remove_from_hass()

    @callback
    def _update_reading(
        self, device_key: str, reading: Weather0_1Reading
    ) -> None:
        if device_key != self._device_key:
            return
        self._reading = reading
        self.async_write_ha_state()

    @property
    def native_value(self) -> float | int | str | None:
        if self._reading is None:
            return None
        if self._kind == "temperature":
            return self._reading.temperature
        if self._kind == "humidity":
            return self._reading.humidity
        return "ok" if self._reading.battery_ok else "low"

    @property
    def extra_state_attributes(self) -> dict[str, int | bool]:
        if self._reading is None:
            return {}
        return {
            "sensor_id": self._reading.sensor_id,
            "channel": self._reading.channel,
            "manual_mode": self._reading.manual_mode,
        }
