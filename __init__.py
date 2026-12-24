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
from .device_options import remove_approved_device

PLATFORMS = [Platform.SWITCH, Platform.EVENT, Platform.SENSOR]


def _reload_signature(entry: ConfigEntry) -> tuple:
    """Return the persisted options that require platform recreation."""
    approved = entry.options.get(CONF_APPROVED_DEVICES, {})
    return (
        tuple(entry.options.get(CONF_PROTOCOL_WHITELIST, [])),
        entry.options.get(CONF_LEARNING_DURATION),
        tuple(sorted((key, repr(value)) for key, value in approved.items())),
    )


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
        "reload_signature": _reload_signature(entry),
        "rf_diagnostic_listeners": set(),
        "rf_diagnostics": (
            existing_runtime.get("rf_diagnostics", {"quality": 0, "status": "idle"})
            if isinstance(existing_runtime, dict)
            else {"quality": 0, "status": "idle"}
        ),
    }
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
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
    removed_device = approved[removed_key]
    options, _ = remove_approved_device(dict(entry.options), removed_key)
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
    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload platforms after persisted device or protocol changes."""
    runtime = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    signature = _reload_signature(entry)
    if runtime.get("reload_signature") == signature:
        return
    await hass.config_entries.async_reload(entry.entry_id)