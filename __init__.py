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

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "learning_until": 0.0,
        "learning_listeners": set(),
    }

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload platforms after approved devices or options change."""
    await hass.config_entries.async_reload(entry.entry_id)