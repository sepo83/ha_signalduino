from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import (
    CONF_APPROVED_DEVICES,
    CONF_LEARNING_DURATION,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    DOMAIN,
)
from .protocols import DEFAULT_PROTOCOL_IDS
from .notifications import fire_activity

PLATFORMS = [Platform.SWITCH, Platform.EVENT, Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    options = dict(entry.options)
    options.setdefault(CONF_PROTOCOL_WHITELIST, list(DEFAULT_PROTOCOL_IDS))
    options.setdefault(CONF_LEARNING_DURATION, 120)
    options.setdefault(CONF_PENDING_DEVICES, {})
    options.setdefault(CONF_APPROVED_DEVICES, {})

    if options != dict(entry.options):
        hass.config_entries.async_update_entry(entry, options=options)

    existing_runtime = hass.data.setdefault(DOMAIN, {}).get(entry.entry_id)
    runtime = {
        "learning_until": (
            existing_runtime.get("learning_until", 0.0)
            if isinstance(existing_runtime, dict)
            else 0.0
        ),
        "learning_listeners": set(),
        "weather_listeners": set(),
        "weather_readings": (
            existing_runtime.get("weather_readings", {})
            if isinstance(existing_runtime, dict)
            else {}
        ),
    }
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        # Runtime remains available across platform reloads caused by config updates.
        pass
    return unloaded


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    entry: ConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Remove an approved RF device from the integration options."""
    approved = dict(entry.options.get(CONF_APPROVED_DEVICES, {}))
    device_keys = {
        identifier
        for domain, identifier in device_entry.identifiers
        if domain == DOMAIN and identifier in approved
    }
    if not device_keys:
        return False

    removed_key = next(iter(device_keys))
    removed_device = approved.pop(removed_key)
    options = dict(entry.options)
    options[CONF_APPROVED_DEVICES] = approved
    hass.config_entries.async_update_entry(entry, options=options)

    runtime = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    runtime.setdefault("weather_readings", {}).pop(removed_key, None)
    fire_activity(
        hass,
        entry.entry_id,
        "sender_removed",
        sensor_id=removed_key,
        name=removed_device.get("name"),
    )
    hass.async_create_task(hass.config_entries.async_reload(entry.entry_id))
    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload platforms after approved devices or options change."""
    await hass.config_entries.async_reload(entry.entry_id)
    # Pending candidates and protocol options are handled without resetting the
    # in-memory learning timer. Approval/rejection reloads explicitly in the
    # options flow after the entry options have been persisted.