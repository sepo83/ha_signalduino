from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import (
    CONF_APPROVED_DEVICES,
    CONF_GATEWAY_CAN_RECEIVE,
    CONF_GATEWAY_CAN_TRANSMIT,
    CONF_GATEWAY_FREQUENCY_HZ,
    CONF_LEARNING_DURATION,
    CONF_OPTIONS_SCHEMA_VERSION,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    CONF_SOURCE_ID,
    DEFAULT_LEARNING_DURATION,
    DEFAULT_GATEWAY_FREQUENCY_HZ,
    DOMAIN,
    OPTIONS_SCHEMA_VERSION,
)
from .migrations import migrate_options_v1_to_v2
from .protocols import DEFAULT_PROTOCOL_IDS
from .notifications import fire_activity
from .device_options import (
    gateway_device_identifier,
    platform_reload_signature,
    remove_approved_device,
    removable_device_key,
)
from .models import SignalDuinoRuntimeData

PLATFORMS = [Platform.BUTTON, Platform.SWITCH, Platform.EVENT, Platform.SENSOR]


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


def _migrate_device_registry_identifiers(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Scope legacy sender identifiers to their gateway when safe."""
    registry = dr.async_get(hass)
    source_id = entry.data[CONF_SOURCE_ID]
    approved = entry.options.get(CONF_APPROVED_DEVICES, {})
    for device_key in approved:
        legacy_device = registry.async_get_device(
            identifiers={(DOMAIN, device_key)}
        )
        if legacy_device is None:
            continue
        if legacy_device.config_entries != {entry.entry_id}:
            continue
        scoped_identifier = gateway_device_identifier(source_id, device_key)
        if registry.async_get_device(
            identifiers={(DOMAIN, scoped_identifier)}
        ) is not None:
            continue
        registry.async_update_device(
            legacy_device.id,
            new_identifiers={(DOMAIN, scoped_identifier)},
        )


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate SignalDuino config entries to the current version."""
    if entry.version > 2:
        return False
    if entry.version == 2:
        options = migrate_options_v1_to_v2(dict(entry.options))
        if options != dict(entry.options):
            hass.config_entries.async_update_entry(entry, options=options)
        return True

    options = migrate_options_v1_to_v2(dict(entry.options))
    hass.config_entries.async_update_entry(entry, options=options, version=2)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    gateway_data = dict(entry.data)
    gateway_data.setdefault(CONF_GATEWAY_FREQUENCY_HZ, DEFAULT_GATEWAY_FREQUENCY_HZ)
    gateway_data.setdefault(CONF_GATEWAY_CAN_RECEIVE, True)
    gateway_data.setdefault(CONF_GATEWAY_CAN_TRANSMIT, False)
    if gateway_data != dict(entry.data):
        hass.config_entries.async_update_entry(entry, data=gateway_data)

    options = dict(entry.options)
    options.setdefault(CONF_OPTIONS_SCHEMA_VERSION, OPTIONS_SCHEMA_VERSION)
    options.setdefault(CONF_PROTOCOL_WHITELIST, list(DEFAULT_PROTOCOL_IDS))
    options.setdefault(CONF_LEARNING_DURATION, DEFAULT_LEARNING_DURATION)
    options.setdefault(CONF_PENDING_DEVICES, {})
    options.setdefault(CONF_APPROVED_DEVICES, {})

    if options != dict(entry.options):
        hass.config_entries.async_update_entry(entry, options=options)

    existing_runtime = getattr(entry, "runtime_data", None)
    runtime = SignalDuinoRuntimeData()
    if isinstance(existing_runtime, SignalDuinoRuntimeData):
        runtime.learning_until = existing_runtime.learning_until
        runtime.payload_readings = existing_runtime.payload_readings
        runtime.rf_diagnostics = existing_runtime.rf_diagnostics
    runtime.reload_signature = _reload_signature(entry)
    entry.runtime_data = runtime

    _migrate_device_registry_identifiers(hass, entry)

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
    """Remove an approved RF device from the integration options."""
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