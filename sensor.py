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
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from .const import CONF_APPROVED_DEVICES, CONF_SOURCE_ID, DOMAIN
from .itv1 import Weather0_1Reading, Weather0_4Reading, decode_weather0_1_payload, decode_weather0_4_payload
from .notifications import fire_activity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up learning and decoded weather sensor entities."""
    entities: list[SensorEntity] = [
        LearningTimeRemainingSensor(hass, entry),
        RfDiagnosticsSensor(hass, entry, "quality"),
        RfDiagnosticsSensor(hass, entry, "status"),
    ]
    for device_key, device in entry.options.get(CONF_APPROVED_DEVICES, {}).items():
        encoding = device.get("encoding")
        if encoding not in {"weather0.1", "weather0.4"}:
            continue
        kinds = ["temperature", "battery"]
        if encoding == "weather0.1":
            kinds.insert(1, "humidity")
        entities.extend(
            Weather0_1Sensor(entry, device_key, device, kind) for kind in kinds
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
        self._attr_translation_key = "learning_time_remaining"
        self._attr_icon = "mdi:timer-sand"
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, f"gateway_{entry.data[CONF_SOURCE_ID]}")},
            name=f"SignalDuino {entry.data[CONF_SOURCE_ID]}",
            manufacturer="SignalDuino",
            model="SignalDuino Gateway",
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


class RfDiagnosticsSensor(SensorEntity):
    """Expose estimated RF burst quality and the latest receive status."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, kind: str) -> None:
        self.hass = hass
        self._entry = entry
        self._kind = kind
        self._attr_unique_id = f"{entry.entry_id}_rf_{kind}"
        self._attr_translation_key = f"rf_{kind}"
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, f"gateway_{entry.data[CONF_SOURCE_ID]}")},
            name=f"SignalDuino {entry.data[CONF_SOURCE_ID]}",
            manufacturer="SignalDuino",
            model="SignalDuino Gateway",
        )
        if kind == "quality":
            self._attr_native_unit_of_measurement = PERCENTAGE
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_icon = "mdi:signal"
        else:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = [
                "idle",
                "ok",
                "malformed",
                "decode_failed",
                "protocol_disabled",
                "candidate",
            ]
            self._attr_icon = "mdi:radio-tower"

    @property
    def native_value(self) -> int | str | None:
        diagnostics = self.hass.data[DOMAIN][self._entry.entry_id].get(
            "rf_diagnostics", {}
        )
        if self._kind == "quality":
            quality = diagnostics.get("quality")
            return int(quality) if quality is not None else None
        return str(diagnostics.get("status", "idle"))

    @property
    def available(self) -> bool:
        """Report RF quality as available only after a reception."""
        if self._kind != "quality":
            return True
        diagnostics = self.hass.data[DOMAIN][self._entry.entry_id].get(
            "rf_diagnostics", {}
        )
        return diagnostics.get("quality") is not None

    @property
    def extra_state_attributes(self) -> dict:
        diagnostics = self.hass.data[DOMAIN][self._entry.entry_id].get(
            "rf_diagnostics", {}
        )
        return dict(diagnostics)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        listeners = self.hass.data[DOMAIN][self._entry.entry_id].setdefault(
            "rf_diagnostic_listeners", set()
        )
        listeners.add(self._diagnostics_changed)

    async def async_will_remove_from_hass(self) -> None:
        self.hass.data[DOMAIN][self._entry.entry_id].setdefault(
            "rf_diagnostic_listeners", set()
        ).discard(self._diagnostics_changed)
        await super().async_will_remove_from_hass()

    @callback
    def _diagnostics_changed(self) -> None:
        self.async_write_ha_state()


class Weather0_1Sensor(SensorEntity):
    """One decoded value from a protocol 0.1 or 0.4 weather sensor."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: ConfigEntry, device_key: str, device: dict, kind: str) -> None:
        self._entry_id = entry.entry_id
        self._device_key = device_key
        self._kind = kind
        self._reading: Weather0_1Reading | Weather0_4Reading | None = None
        raw_bits = device.get("raw_bits")
        if isinstance(raw_bits, str):
            self._reading = (
                decode_weather0_1_payload(raw_bits)
                if device.get("encoding") == "weather0.1"
                else decode_weather0_4_payload(raw_bits)
            )
        self._attr_unique_id = f"{entry.entry_id}_{device_key}_{kind}"
        self._attr_translation_key = f"weather_{kind}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_key)},
            name=device.get("name") or device.get("address") or device_key,
            manufacturer="SignalDuino",
            model=f"Protocol {device.get('protocol_id', '0.1')} / {device.get('encoding', 'weather')}",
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
        cached_reading = runtime.setdefault("weather_readings", {}).get(self._device_key)
        if cached_reading is not None:
            self._reading = cached_reading
            self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        runtime = self.hass.data[DOMAIN][self._entry_id]
        runtime.setdefault("weather_listeners", set()).discard(self._update_reading)
        await super().async_will_remove_from_hass()

    @callback
    def _update_reading(
        self,
        device_key: str,
        reading: Weather0_1Reading | Weather0_4Reading,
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
            attributes["channel"] = self._reading.channel
        else:
            attributes["trend"] = self._reading.trend
        return attributes
