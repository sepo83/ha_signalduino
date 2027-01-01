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
from .protocols import protocol_spec_for_id
from .device_options import approved_device_frame
from .receiver import decode_frame_payload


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
        spec = protocol_spec_for_id(str(device.get("protocol_id", "")))
        if spec is None or spec.payload_decoder is None:
            continue
        reading = decode_frame_payload(approved_device_frame(device))
        kinds = [
            entity.kind
            for entity in spec.payload_entities
            if not entity.optional
            or (
                reading is not None
                and getattr(reading, entity.value_field, None) is not None
            )
        ]
        entities.extend(
            Weather0_1Sensor(entry, device_key, device, kind) for kind in kinds
        )
    async_add_entities(entities)
