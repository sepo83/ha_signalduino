"""Decoded weather payload sensor entities."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfPressure, UnitOfTemperature
from homeassistant.core import callback

from ..const import CONF_SOURCE_ID
from ..device_options import approved_device_frame
from ..receiver import decode_frame_payload
from ..protocols import protocol_spec_for_id
from .device_info import apply_sender_area, sender_device_info


class Weather0_1Sensor(SensorEntity):
    """One decoded value from a registered weather payload protocol."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: ConfigEntry, device_key: str, device: dict, kind: str) -> None:
        self._entry = entry
        self._source_id = entry.data[CONF_SOURCE_ID]
        self._device_key = device_key
        self._kind = kind
        self._protocol_id = str(device.get("protocol_id", ""))
        self._area_id = device.get("area_id")
        self._reading: Any | None = None
        if isinstance(device.get("raw_bits"), str):
            self._reading = decode_frame_payload(approved_device_frame(device))
        spec = protocol_spec_for_id(self._protocol_id)
        metadata = (
            spec.payload_metadata(self._reading)
            if spec is not None
            and spec.payload_metadata is not None
            and self._reading is not None
            else None
        )
        model = (
            f"Protocol {device.get('protocol_id', '0.1')} / "
            f"{device.get('encoding', 'weather')}"
        )
        if metadata is not None and metadata.model_suffix is not None:
            model += metadata.model_suffix
        self._attr_unique_id = f"{entry.entry_id}_{device_key}_{kind}"
        self._attr_translation_key = f"weather_{kind}"
        self._attr_device_info = sender_device_info(
            entry.data[CONF_SOURCE_ID],
            device_key,
            name=device.get("name") or device.get("address") or device_key,
            model=model,
            gateway_device_id=entry.runtime_data.gateway_device_id,
        )
        if kind == "temperature":
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
        elif kind == "humidity":
            self._attr_device_class = SensorDeviceClass.HUMIDITY
            self._attr_native_unit_of_measurement = PERCENTAGE
        elif kind == "pressure":
            self._attr_device_class = SensorDeviceClass.PRESSURE
            self._attr_native_unit_of_measurement = UnitOfPressure.HPA
        elif kind == "wind_speed" or kind == "gust_speed":
            self._attr_device_class = getattr(SensorDeviceClass, "WIND_SPEED", None)
            self._attr_native_unit_of_measurement = "m/s"
        elif kind == "wind_direction":
            self._attr_native_unit_of_measurement = "°"
        elif kind == "rainfall":
            self._attr_device_class = getattr(SensorDeviceClass, "PRECIPITATION", None)
            self._attr_native_unit_of_measurement = "mm"
        elif kind == "uv_index":
            self._attr_native_unit_of_measurement = "UVI"
        elif kind == "illuminance":
            self._attr_device_class = getattr(SensorDeviceClass, "ILLUMINANCE", None)
            self._attr_native_unit_of_measurement = "lx"
        elif kind == "battery":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["ok", "low"]
            self._attr_state_class = None
        else:
            self._attr_state_class = SensorStateClass.MEASUREMENT

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        runtime = self._entry.runtime_data
        runtime.payload_listeners.add(self._update_reading)
        cached_reading = runtime.payload_readings.get(self._device_key)
        if cached_reading is not None:
            self._reading = cached_reading
            self.async_write_ha_state()
        apply_sender_area(
            self.hass,
            self._entry.entry_id,
            self._source_id,
            self._device_key,
            self._area_id,
        )

    async def async_will_remove_from_hass(self) -> None:
        self._entry.runtime_data.payload_listeners.discard(self._update_reading)
        await super().async_will_remove_from_hass()

    @callback
    def _update_reading(
        self,
        device_key: str,
        reading: Any,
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
        if self._kind == "battery":
            return "ok" if self._reading.battery_ok else "low"
        return getattr(self._reading, self._kind, None)

    @property
    def extra_state_attributes(self) -> dict[str, int | bool | str]:
        if self._reading is None:
            return {}
        attributes: dict[str, int | bool | str] = {"sensor_id": self._reading.sensor_id}
        manual_mode = getattr(self._reading, "manual_mode", None)
        if manual_mode is not None:
            attributes["manual_mode"] = manual_mode
        spec = protocol_spec_for_id(self._protocol_id)
        if spec is not None and spec.payload_metadata is not None:
            attributes.update(spec.payload_metadata(self._reading).attributes)
        return attributes
