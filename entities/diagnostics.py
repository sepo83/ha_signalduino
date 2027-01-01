"""HA SignalDuino diagnostic sensor entities."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant, callback

from ..const import CONF_SOURCE_ID
from .device_info import gateway_device_info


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
        self._attr_device_info = gateway_device_info(entry.data[CONF_SOURCE_ID])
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
                "contract_incompatible",
            ]
            self._attr_icon = "mdi:radio-tower"

    @property
    def native_value(self) -> int | str | None:
        diagnostics = self._entry.runtime_data.rf_diagnostics
        if self._kind == "quality":
            quality = diagnostics.get("quality")
            return int(quality) if quality is not None else None
        return str(diagnostics.get("status", "idle"))

    @property
    def available(self) -> bool:
        return self._kind != "quality" or (
            self._entry.runtime_data.rf_diagnostics.get("quality") is not None
        )

    @property
    def extra_state_attributes(self) -> dict:
        return dict(self._entry.runtime_data.rf_diagnostics)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._entry.runtime_data.rf_diagnostic_listeners.add(
            self._diagnostics_changed
        )

    async def async_will_remove_from_hass(self) -> None:
        self._entry.runtime_data.rf_diagnostic_listeners.discard(
            self._diagnostics_changed
        )
        await super().async_will_remove_from_hass()

    @callback
    def _diagnostics_changed(self) -> None:
        self.async_write_ha_state()
