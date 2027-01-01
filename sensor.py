"""Learning-mode remaining-time sensor for HA SignalDuino."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_APPROVED_DEVICES
from .entities.diagnostics import RfDiagnosticsSensor
from .entities.learning import LearningTimeRemainingSensor
from .entities.weather import Weather0_1Sensor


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
        if encoding not in {
            "weather0.1",
            "weather0.4",
            "weather125",
            "weather204",
            "weather205",
        }:
            continue
        if encoding == "weather204":
            kinds = [
                "temperature",
                "humidity",
                "battery",
                "wind_direction",
                "wind_speed",
                "gust_speed",
                "rainfall",
                "uv_index",
                "illuminance",
            ]
        elif encoding == "weather125":
            kinds = ["temperature", "humidity", "battery"]
        elif encoding == "weather205":
            kinds = ["temperature", "humidity", "pressure", "battery"]
        else:
            kinds = ["temperature", "battery"]
        if encoding == "weather0.1":
            from .device_options import approved_device_frame
            from .receiver import decode_frame_payload

            reading = decode_frame_payload(approved_device_frame(device))
            if getattr(reading, "humidity", None) is not None:
                kinds.insert(1, "humidity")
        entities.extend(
            Weather0_1Sensor(entry, device_key, device, kind) for kind in kinds
        )
    async_add_entities(entities)
