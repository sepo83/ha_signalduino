from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import (
    CONF_APPROVED_DEVICES,
    CONF_GATEWAY_CAN_RECEIVE,
    CONF_GATEWAY_FREQUENCY_HZ,
    CONF_SOURCE_ID,
    CONFIG_ENTRY_VERSION,
    DOMAIN,
)
from .migrations import (
    gateway_data_matches_current_schema,
    migrate_options_from_v2,
    migrate_options_from_v3,
    options_match_current_schema,
)
from .notifications import fire_activity
from .entities.device_info import ensure_gateway_device
from .device_options import (
    platform_reload_signature,
    remove_approved_device,
    removable_device_key,
)
from .models import SignalDuinoRuntimeData

PLATFORMS = [Platform.SWITCH, Platform.EVENT, Platform.SENSOR]


def _entry_platforms(entry: ConfigEntry) -> tuple[Platform, ...]:
    """Return platforms supported by the configured gateway capabilities."""
    if not bool(entry.data.get(CONF_GATEWAY_CAN_RECEIVE, True)):
        return (Platform.EVENT,)
    return tuple(PLATFORMS)


def _reload_signature(entry: ConfigEntry) -> tuple:
    """Return the persisted options that require platform recreation."""
    return platform_reload_signature(
        str(entry.data.get(CONF_SOURCE_ID, "")), dict(entry.options)
    )


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate supported 0.3/0.4 entries or reject unsupported legacy schemas."""
    if entry.version in (2, 3) and gateway_data_matches_current_schema(dict(entry.data)):
        options = (
            migrate_options_from_v2(
                dict(entry.options), entry.data.get(CONF_GATEWAY_FREQUENCY_HZ)
            )
            if entry.version == 2
            else migrate_options_from_v3(
                dict(entry.options), entry.data.get(CONF_GATEWAY_FREQUENCY_HZ)
            )
        )
        if options is None:
            return False
        hass.config_entries.async_update_entry(
            entry,
            version=CONFIG_ENTRY_VERSION,
            options=options,
        )
        return True
    if entry.version != CONFIG_ENTRY_VERSION:
        return False
    return (
        gateway_data_matches_current_schema(dict(entry.data))
        and options_match_current_schema(dict(entry.options))
    )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not (
        entry.version == CONFIG_ENTRY_VERSION
        and gateway_data_matches_current_schema(dict(entry.data))
        and options_match_current_schema(dict(entry.options))
    ):
        return False

    existing_runtime = getattr(entry, "runtime_data", None)
    runtime = SignalDuinoRuntimeData()
    if isinstance(existing_runtime, SignalDuinoRuntimeData):
        runtime.learning_until = existing_runtime.learning_until
        runtime.payload_readings = existing_runtime.payload_readings
        runtime.rf_diagnostics = existing_runtime.rf_diagnostics
    runtime.reload_signature = _reload_signature(entry)
    runtime.gateway_device_id = ensure_gateway_device(hass, entry)
    entry.runtime_data = runtime

    await hass.config_entries.async_forward_entry_setups(
        entry, list(_entry_platforms(entry))
    )
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(
        entry, list(_entry_platforms(entry))
    )
    if unloaded:
        # Runtime remains available across platform reloads caused by config updates.
        pass
    return unloaded


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    entry: ConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Remove only approved RF senders, never the gateway service device."""
    gateway_identifiers = {
        identifier
        for identifier_domain, identifier in device_entry.identifiers
        if identifier_domain == DOMAIN
    }
    if f"gateway_{entry.data[CONF_SOURCE_ID]}" in gateway_identifiers:
        return False

    approved = dict(entry.options.get(CONF_APPROVED_DEVICES, {}))
    removed_key = removable_device_key(
        approved,
        device_entry.identifiers,
        DOMAIN,
        entry.data[CONF_SOURCE_ID],
    )
    if removed_key is None:
        return False

    removed_device = approved[removed_key]
    options, _ = remove_approved_device(dict(entry.options), removed_key)
    hass.config_entries.async_update_entry(entry, options=options)

    entry.runtime_data.payload_readings.pop(removed_key, None)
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
    signature = _reload_signature(entry)
    if entry.runtime_data.reload_signature == signature:
        return
    await hass.config_entries.async_reload(entry.entry_id)