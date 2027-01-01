"""Shared Home Assistant device metadata for gateways and learned senders."""

from __future__ import annotations

import logging

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers import device_registry as dr

from ..const import DOMAIN
from ..device_options import (
    gateway_device_identifier,
    gateway_service_device_identifier,
)


MANUFACTURER = "HA SignalDuino"
GATEWAY_MODEL = "HA SignalDuino Gateway"
_LOGGER = logging.getLogger(__name__)


def gateway_device_info(source_id: str) -> DeviceInfo:
    """Build DeviceInfo for a gateway represented as a service device."""
    return DeviceInfo(
        entry_type=DeviceEntryType.SERVICE,
        identifiers={(DOMAIN, gateway_service_device_identifier(source_id))},
        name=f"HA SignalDuino {source_id}",
        manufacturer=MANUFACTURER,
        model=GATEWAY_MODEL,
    )


def sender_device_info(
    source_id: str,
    device_key: str,
    *,
    name: str,
    model: str,
) -> DeviceInfo:
    """Build gateway-scoped DeviceInfo for an approved sender."""
    return DeviceInfo(
        identifiers={(DOMAIN, gateway_device_identifier(source_id, device_key))},
        name=name,
        manufacturer=MANUFACTURER,
        model=model,
        via_device=(DOMAIN, gateway_service_device_identifier(source_id)),
    )


def apply_sender_area(
    hass, source_id: str, device_key: str, area_id: str | None
) -> None:
    """Apply a stored area to an existing gateway-scoped sender device."""
    if not area_id:
        return
    registry = dr.async_get(hass)
    device_entry = registry.async_get_device(
        identifiers={(DOMAIN, gateway_device_identifier(source_id, device_key))}
    )
    if device_entry is not None:
        registry.async_update_device(device_entry.id, area_id=area_id)


def link_gateway_to_esphome_device(
    hass, source_id: str, esphome_device_id: str | None
) -> bool:
    """Link a gateway service device to its verified ESPHome device."""
    if not isinstance(esphome_device_id, str) or not esphome_device_id:
        return False

    registry = dr.async_get(hass)
    esphome_device = registry.async_get(esphome_device_id)
    if esphome_device is None:
        return False
    if not any(
        (config_entry := hass.config_entries.async_get_entry(config_entry_id))
        is not None
        and config_entry.domain == "esphome"
        for config_entry_id in esphome_device.config_entries
    ):
        _LOGGER.debug("Ignoring non-ESPHome gateway device reference")
        return False

    gateway = registry.async_get_device(
        identifiers={(DOMAIN, gateway_service_device_identifier(source_id))}
    )
    if gateway is None or gateway.id == esphome_device.id:
        return False
    if gateway.via_device_id == esphome_device.id:
        return True

    registry.async_update_device(
        gateway.id,
        via_device_id=esphome_device.id,
    )
    return True
