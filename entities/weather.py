"""Decoded weather payload sensor entities."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import callback

from ..const import CONF_SOURCE_ID
from ..device_options import approved_device_frame
from ..weather0_1 import Weather0_1Reading
from ..weather0_4 import Weather0_4Reading
from ..receiver import decode_frame_payload
from .device_info import apply_sender_area, sender_device_info


class Weather0_1Sensor(SensorEntity):
    """One decoded value from a protocol 0.1 or 0.4 weather sensor."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: ConfigEntry, device_key: str, device: dict, kind: str) -> None:
        self._entry = entry
        self._source_id = entry.data[CONF_SOURCE_ID]
        self._device_key = device_key
        self._kind = kind
        self._area_id = device.get("area_id")
        self._reading: Weather0_1Reading | Weather0_4Reading | None = None
        if isinstance(device.get("raw_bits"), str):
            self._reading = decode_frame_payload(approved_device_frame(device))
        self._attr_unique_id = f"{entry.entry_id}_{device_key}_{kind}"
        self._attr_translation_key = f"weather_{kind}"
        self._attr_device_info = sender_device_info(
            entry.data[CONF_SOURCE_ID],
            device_key,
            name=device.get("name") or device.get("address") or device_key,
            model=(
                f"Protocol {device.get('protocol_id', '0.1')} / "
                f"{device.get('encoding', 'weather')}"
            ),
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
        runtime = self._entry.runtime_data
        runtime.payload_listeners.add(self._update_reading)
        cached_reading = runtime.payload_readings.get(self._device_key)
        if cached_reading is not None:
            self._reading = cached_reading
            self.async_write_ha_state()
        apply_sender_area(
            self.hass, self._source_id, self._device_key, self._area_id
        )

    async def async_will_remove_from_hass(self) -> None:
        self._entry.runtime_data.payload_listeners.discard(self._update_reading)
        await super().async_will_remove_from_hass()

    @callback
    def _update_reading(
        self,
        device_key: str,
        reading: Weather0_1Reading | Weather0_4Reading,
    ) -> None:
        if device_key == self._device_key:
            self._reading = reading
            self.async_write_ha_state()

    @property
    def native_value(self) -> float | int | str | None:
        if self._reading is None:
            return None
        if self._kind == "temperature":
            return self._reading.temperature
        if self._kind == "humidity":
            return getattr(self._reading, "humidity", None)
        return "ok" if self._reading.battery_ok else "low"

    @property
    def extra_state_attributes(self) -> dict[str, int | bool | str]:
        if self._reading is None:
            return {}
        attributes: dict[str, int | bool | str] = {
            "sensor_id": self._reading.sensor_id,
            "manual_mode": self._reading.manual_mode,
        }
        if isinstance(self._reading, Weather0_1Reading):
            attributes["model"] = self._reading.model
            if self._reading.channel is not None:
                attributes["channel"] = self._reading.channel
            if self._reading.manual_mode is None:
                del attributes["manual_mode"]
            if self._reading.trend is not None:
                attributes["trend"] = self._reading.trend
        else:
            attributes["trend"] = self._reading.trend
        return attributes
