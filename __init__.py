from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import (
    CONF_APPROVED_DEVICES,
    CONF_LEARNING_DURATION,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    DOMAIN,
)
from .protocols import DEFAULT_PROTOCOL_IDS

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


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload platforms after approved devices or options change."""
    await hass.config_entries.async_reload(entry.entry_id)
    # Pending candidates and protocol options are handled without resetting the
    # in-memory learning timer. Approval/rejection reloads explicitly in the
    # options flow after the entry options have been persisted.