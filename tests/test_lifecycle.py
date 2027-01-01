"""Executable Home Assistant lifecycle tests using a minimal local harness."""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest


ROOT = Path(__file__).parents[1]
PACKAGE = "ha_signalduino_lifecycle_test"


class FakeBus:
    def __init__(self) -> None:
        self.listeners = []
        self.events = []

    def async_listen(self, event_type, callback):
        unsubscribe = lambda: self.listeners.remove((event_type, callback))
        self.listeners.append((event_type, callback))
        return unsubscribe

    def async_fire(self, event_type, data):
        self.events.append(SimpleNamespace(type=event_type, data=data))
        for listened_type, callback in tuple(self.listeners):
            if listened_type == event_type:
                callback(self.events[-1])


class FakeConfigEntries:
    def __init__(self) -> None:
        self.forwarded = []
        self.unloaded = []
        self.updated = []
        self.entries = {}
        self.reloaded = []

    def async_get_entry(self, entry_id):
        return self.entries.get(entry_id)

    async def async_forward_entry_setups(self, entry, platforms):
        self.forwarded.append((entry, tuple(platforms)))

    async def async_unload_platforms(self, entry, platforms):
        self.unloaded.append((entry, tuple(platforms)))
        return True

    def async_update_entry(self, entry, **changes):
        self.updated.append((entry, changes))
        for key, value in changes.items():
            if key == "options":
                entry.options = value
            elif key == "data":
                entry.data = value
            else:
                setattr(entry, key, value)

    async def async_reload(self, entry_id):
        self.reloaded.append(entry_id)


class FakeHass:
    def __init__(self) -> None:
        self.bus = FakeBus()
        self.config_entries = FakeConfigEntries()
        self.config = SimpleNamespace(language="en")
        self.data = {}


class FakeEntity:
    def __init__(self) -> None:
        self.hass = None
        self.state_writes = 0
        self.triggered = []

    async def async_added_to_hass(self):
        return None

    async def async_will_remove_from_hass(self):
        return None

    def async_write_ha_state(self):
        self.state_writes += 1

    def _trigger_event(self, event_type, data):
        self.triggered.append((event_type, data))


class FakeEntry:
    def __init__(self, *, receive=True, approved=None, options=None):
        self.entry_id = "entry-1"
        self.version = 4
        self.data = {
            "source_id": "rf-gateway-433",
            "gateway_frequency_hz": 433_920_000,
            "gateway_can_receive": receive,
            "gateway_can_transmit": False,
        }
        self.options = options or {
            "options_schema_version": 4,
            "protocol_whitelist": ["3", "32.1", "41"],
            "learning_duration": 30,
            "pending_devices": {},
            "approved_devices": approved or {},
        }
        self.runtime_data = None
        self.unload_callbacks = []
        self.update_listeners = []

    def async_on_unload(self, callback):
        self.unload_callbacks.append(callback)

    def add_update_listener(self, callback):
        self.update_listeners.append(callback)
        return lambda: self.update_listeners.remove(callback)


class FakeRegistry:
    def __init__(self) -> None:
        self.devices = {}
        self.updates = []

    def async_get_device_by_identifier(self, config_entry_id, identifier):
        device = self.devices.get(frozenset({identifier}))
        if device is None:
            return None
        if getattr(device, "config_entry_id", config_entry_id) != config_entry_id:
            return None
        return device

    def async_get_or_create(self, **kwargs):
        identifiers = frozenset(kwargs["identifiers"])
        device = self.devices.get(identifiers)
        if device is None:
            device = SimpleNamespace(
                id=next(iter(identifiers))[1],
                via_device_id=kwargs.get("via_device_id"),
                **{
                    key: value
                    for key, value in kwargs.items()
                    if key
                    not in {
                        "identifiers",
                        "via_device_id",
                    }
                },
            )
            self.devices[identifiers] = device
        return device

    def async_get(self, device_id):
        for device in self.devices.values():
            if device.id == device_id:
                return device
        return None

    def async_update_device(self, device_id, **changes):
        self.updates.append((device_id, changes))
        for device in self.devices.values():
            if device.id == device_id:
                for key, value in changes.items():
                    setattr(device, key, value)


REGISTRY = FakeRegistry()


def _module(name: str, **attributes) -> ModuleType:
    module = ModuleType(name)
    module.__dict__.update(attributes)
    sys.modules[name] = module
    return module


def _install_homeassistant_stubs() -> None:
    _module("homeassistant")
    _module("homeassistant.components")
    _module("homeassistant.helpers")
    _module("homeassistant.config_entries")
    _module("homeassistant.core")
    _module("homeassistant.const")

    config_entries = sys.modules["homeassistant.config_entries"]

    class ConfigFlow:
        def __init_subclass__(cls, **kwargs):
            return super().__init_subclass__()

        def async_show_form(self, **kwargs):
            return {"type": "form", **kwargs}

        def async_create_entry(self, **kwargs):
            return {"type": "create_entry", **kwargs}

        async def async_set_unique_id(self, unique_id):
            self.unique_id = unique_id

        def _abort_if_unique_id_configured(self):
            return None

    class ConfigEntry:
        pass

    class OptionsFlow(ConfigFlow):
        pass

    config_entries.ConfigEntry = ConfigEntry
    config_entries.ConfigFlow = ConfigFlow
    config_entries.OptionsFlow = OptionsFlow
    config_entries.ConfigFlowResult = dict

    core = sys.modules["homeassistant.core"]
    core.HomeAssistant = FakeHass
    core.Event = object
    core.callback = lambda function: function

    const = sys.modules["homeassistant.const"]
    const.PERCENTAGE = "%"
    const.EntityCategory = SimpleNamespace(CONFIG="config", DIAGNOSTIC="diagnostic")
    const.Platform = SimpleNamespace(
        BUTTON="button", SWITCH="switch", EVENT="event", SENSOR="sensor"
    )
    const.UnitOfTime = SimpleNamespace(SECONDS="s")
    const.UnitOfTemperature = SimpleNamespace(CELSIUS="°C")
    const.UnitOfPressure = SimpleNamespace(HPA="hPa")

    _module(
        "homeassistant.components.persistent_notification",
        async_dismiss=lambda *args, **kwargs: None,
        async_create=lambda *args, **kwargs: None,
    )
    sys.modules["homeassistant.components"].persistent_notification = sys.modules[
        "homeassistant.components.persistent_notification"
    ]

    _module("homeassistant.components.event", EventEntity=FakeEntity,
            EventDeviceClass=SimpleNamespace(BUTTON="button", DOORBELL="doorbell"))
    _module("homeassistant.components.sensor", SensorEntity=FakeEntity,
            SensorDeviceClass=SimpleNamespace(
                TEMPERATURE="temperature",
                HUMIDITY="humidity",
                PRESSURE="pressure",
                ENUM="enum",
            ),
            SensorStateClass=SimpleNamespace(MEASUREMENT="measurement"))
    _module("homeassistant.components.switch", SwitchEntity=FakeEntity)
    _module("homeassistant.components.button", ButtonEntity=FakeEntity)

    device_registry = _module("homeassistant.helpers.device_registry")
    device_registry.DeviceEntryType = SimpleNamespace(SERVICE="service")
    device_registry.DeviceInfo = lambda **kwargs: SimpleNamespace(**kwargs)
    device_registry.DeviceEntry = object
    device_registry.async_get = lambda hass: REGISTRY
    sys.modules["homeassistant.helpers"].device_registry = device_registry

    entity_platform = _module("homeassistant.helpers.entity_platform")
    entity_platform.AddConfigEntryEntitiesCallback = object
    event_helpers = _module("homeassistant.helpers.event")
    event_helpers.async_track_time_interval = lambda *args, **kwargs: lambda: None

    selector_names = [
        "AreaSelector", "BooleanSelector", "NumberSelector", "SelectSelector",
        "TextSelector",
    ]
    selectors = _module("homeassistant.helpers.selector")

    class SelectorStub:
        def __init__(self, config=None, *args, **kwargs):
            self.config = config

        def __call__(self, value):
            return value

    for name in selector_names:
        setattr(selectors, name, type(name, (SelectorStub,), {}))

    selectors.SelectSelectorMode = SimpleNamespace(LIST="list", DROPDOWN="dropdown")


def _load_package():
    if PACKAGE in sys.modules:
        return sys.modules[PACKAGE]
    _install_homeassistant_stubs()
    spec = importlib.util.spec_from_file_location(
        PACKAGE,
        ROOT / "__init__.py",
        submodule_search_locations=[str(ROOT)],
    )
    assert spec is not None and spec.loader is not None
    package = importlib.util.module_from_spec(spec)
    sys.modules[PACKAGE] = package
    spec.loader.exec_module(package)
    return package


class HomeAssistantLifecycleTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.integration = _load_package()

    def setUp(self):
        REGISTRY.devices.clear()
        REGISTRY.updates.clear()

    async def test_gateway_links_to_verified_esphome_device_once(self):
        from importlib import import_module

        entry = FakeEntry()
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        hass = FakeHass()
        esphome_config_entry = SimpleNamespace(domain="esphome")
        hass.config_entries.entries["esphome-entry"] = esphome_config_entry
        gateway = SimpleNamespace(
            id="gateway-device",
            via_device_id=None,
        )
        esphome_device = SimpleNamespace(
            id="esphome-device",
            config_entry_id="esphome-entry",
            via_device_id=None,
        )
        REGISTRY.devices[
            frozenset({("ha_signalduino", "gateway_rf-gateway-433")})
        ] = gateway
        REGISTRY.devices[
            frozenset({("esphome", "esphome-device")})
        ] = esphome_device

        event_platform = import_module(f"{PACKAGE}.event")
        await event_platform.async_setup_entry(hass, entry, lambda entities: None)
        event = {
            "source_id": "rf-gateway-433",
            "device_id": "esphome-device",
            "message_type": "MS",
            "gateway_frequency_hz": 433_920_000,
            "message": "MS;P0=300;D=01;CP=0;SP=-1;",
        }

        hass.bus.async_fire("esphome.signalduino_ms", event)
        self.assertEqual(gateway.via_device_id, "esphome-device")
        self.assertEqual(
            REGISTRY.updates,
            [
                (
                    "gateway-device",
                    {"via_device_id": "esphome-device"},
                )
            ],
        )

        hass.bus.async_fire("esphome.signalduino_ms", event)
        self.assertEqual(len(REGISTRY.updates), 1)

    async def test_gateway_link_falls_back_when_device_is_not_esphome(self):
        from importlib import import_module

        entry = FakeEntry()
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        hass = FakeHass()
        hass.config_entries.entries["other-entry"] = SimpleNamespace(domain="other")
        gateway = SimpleNamespace(id="gateway-device", via_device_id=None)
        REGISTRY.devices[
            frozenset({("ha_signalduino", "gateway_rf-gateway-433")})
        ] = gateway
        REGISTRY.devices[frozenset({("other", "other-device")})] = SimpleNamespace(
            id="other-device",
            config_entry_id="other-entry",
        )
        event_platform = import_module(f"{PACKAGE}.event")
        await event_platform.async_setup_entry(hass, entry, lambda entities: None)

        hass.bus.async_fire("esphome.signalduino_ms", {
            "source_id": "rf-gateway-433",
            "device_id": "other-device",
            "message_type": "MS",
            "gateway_frequency_hz": 433_920_000,
            "message": "MS;P0=300;D=01;CP=0;SP=-1;",
        })

        self.assertIsNone(gateway.via_device_id)
        self.assertEqual(REGISTRY.updates, [])

    async def test_gateway_link_fallback_for_missing_or_unknown_device(self):
        from importlib import import_module

        device_info = import_module(f"{PACKAGE}.entities.device_info")
        gateway = SimpleNamespace(id="gateway-device", via_device_id=None)
        REGISTRY.devices[
            frozenset({("ha_signalduino", "gateway_rf-gateway-433")})
        ] = gateway
        hass = FakeHass()

        self.assertFalse(
            device_info.link_gateway_to_esphome_device(
                hass, "entry-1", "rf-gateway-433", None
            )
        )
        self.assertFalse(
            device_info.link_gateway_to_esphome_device(
                hass, "entry-1", "rf-gateway-433", "missing-device"
            )
        )
        self.assertIsNone(gateway.via_device_id)
        self.assertEqual(REGISTRY.updates, [])

    async def test_receive_capability_controls_setup_and_unload(self):
        hass = FakeHass()
        entry = FakeEntry(receive=False)

        self.assertTrue(await self.integration.async_setup_entry(hass, entry))
        gateway = REGISTRY.devices[
            frozenset({("ha_signalduino", "gateway_rf-gateway-433")})
        ]
        self.assertEqual(gateway.id, "gateway_rf-gateway-433")
        self.assertEqual(entry.runtime_data.gateway_device_id, gateway.id)
        self.assertEqual(
            tuple(platform.value if hasattr(platform, "value") else platform
                  for platform in hass.config_entries.forwarded[-1][1]),
            ("event",),
        )
        self.assertTrue(await self.integration.async_unload_entry(hass, entry))
        self.assertEqual(
            tuple(platform.value if hasattr(platform, "value") else platform
                  for platform in hass.config_entries.unloaded[-1][1]),
            ("event",),
        )

    def test_sender_device_info_uses_gateway_device_id(self):
        from importlib import import_module

        device_info = import_module(f"{PACKAGE}.entities.device_info")
        info = device_info.sender_device_info(
            "rf-gateway-433",
            "itv1_1234",
            name="Remote",
            model="ITv1",
            gateway_device_id="gateway-device",
        )

        self.assertEqual(info.via_device_id, "gateway-device")
        self.assertFalse(hasattr(info, "via_device"))

    async def test_config_entry_reload_only_follows_significant_changes(self):
        hass = FakeHass()
        entry = FakeEntry()
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        entry.runtime_data.reload_signature = self.integration._reload_signature(entry)

        await self.integration.async_reload_entry(hass, entry)
        self.assertEqual(hass.config_entries.reloaded, [])

        entry.options["approved_devices"] = {
            "ev1527_101010": {"protocol_id": "3", "encoding": "ev1527"}
        }
        await self.integration.async_reload_entry(hass, entry)
        self.assertEqual(hass.config_entries.reloaded, [entry.entry_id])

    async def test_weather_entity_add_remove_updates_listeners_and_area(self):
        from importlib import import_module

        weather = import_module(f"{PACKAGE}.entities.weather")
        device_key = "weather0.1_P0.1#Mebus:9B"
        entry = FakeEntry(approved={device_key: {}})
        entry.options["approved_devices"] = {
            device_key: {
                "protocol_id": "0.1",
                "encoding": "weather0.1",
                "address": "P0.1#Mebus:9B",
                "command": "0" * 24,
                "raw_bits": "0" * 24,
                "name": "Garden",
                "role": "weather",
                "area_id": None,
            }
        }
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        entity = weather.Weather0_1Sensor(
            entry, device_key, entry.options["approved_devices"][device_key], "temperature"
        )
        entity.hass = FakeHass()

        await entity.async_added_to_hass()
        self.assertIn(entity._update_reading, entry.runtime_data.payload_listeners)
        await entity.async_will_remove_from_hass()
        self.assertNotIn(entity._update_reading, entry.runtime_data.payload_listeners)

    async def test_all_platform_entities_complete_add_remove_lifecycle(self):
        from importlib import import_module

        platform_names = ("switch", "event", "sensor")
        device_key = "ev1527_101010"
        approved = {
            device_key: {
                "protocol_id": "3",
                "encoding": "ev1527",
                "address": "101010",
                "command": "0001",
                "raw_bits": "1010100001",
                "name": "Remote",
                "role": "button",
                "area_id": None,
            }
        }
        entry = FakeEntry(approved=approved)
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        hass = FakeHass()
        produced = []

        for platform_name in platform_names:
            platform = import_module(f"{PACKAGE}.{platform_name}")
            await platform.async_setup_entry(
                hass, entry, lambda entities: produced.extend(entities)
            )

        self.assertTrue(produced)
        self.assertGreaterEqual(len(produced), 5)
        for entity in produced:
            entity.hass = hass
            await entity.async_added_to_hass()
        for entity in reversed(produced):
            await entity.async_will_remove_from_hass()

        self.assertFalse(entry.runtime_data.learning_listeners)
        self.assertFalse(entry.runtime_data.rf_diagnostic_listeners)
        self.assertFalse(entry.runtime_data.payload_listeners)

    async def test_repeated_learning_switch_stops_emit_one_end_activity(self):
        from importlib import import_module

        learning_module = import_module(f"{PACKAGE}.entities.learning")
        hass = FakeHass()
        entry = FakeEntry()
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        entry.runtime_data.learning_until = 30.0
        control = learning_module.LearningModeSwitch(hass, entry)

        await control.async_turn_off()
        await control.async_turn_off()

        ended = [
            event
            for event in hass.bus.events
            if event.data["activity"] == "learning_ended"
        ]
        self.assertEqual(len(ended), 1)
        self.assertEqual(ended[0].data["reason"], "manual")

    async def test_approval_emits_exactly_one_activity_and_rejection_none(self):
        from importlib import import_module

        flows = import_module(f"{PACKAGE}.config_flow")
        candidate_key = "ev1527_101010"
        candidate = {
            "protocol_id": "3",
            "encoding": "ev1527",
            "address": "101010",
            "command": "0001",
            "raw_bits": "1010100001",
        }
        hass = FakeHass()
        entry = FakeEntry(options={
            "pending_devices": {candidate_key: candidate},
            "approved_devices": {},
        })
        flow = flows.SignalDuinoOptionsFlow()
        flow.hass = hass
        flow.config_entry = entry
        flow._draft_options = dict(entry.options)
        flow._selected_candidate = candidate_key
        flow._candidate = candidate

        await flow.async_step_confirm_device({
            "approve_candidate": True,
            "device_name": "Remote",
            "role": "button",
        })
        approved_events = [
            event for event in hass.bus.events
            if event.data["activity"] == "sender_approved"
        ]
        self.assertEqual(len(approved_events), 1)

        rejected_hass = FakeHass()
        flow.hass = rejected_hass
        flow._draft_options = dict(entry.options)
        await flow.async_step_confirm_device({
            "approve_candidate": False,
            "device_name": "Remote",
        })
        self.assertFalse(any(
            event.data["activity"] == "sender_approved"
            for event in rejected_hass.bus.events
        ))

    async def test_device_registry_removal_updates_runtime_and_options(self):
        device_key = "ev1527_101010"
        entry = FakeEntry(approved={device_key: {}})
        entry.options["approved_devices"] = {
            device_key: {
                "protocol_id": "3",
                "encoding": "ev1527",
                "address": "101010",
                "name": "Remote",
            }
        }
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        entry.runtime_data.payload_readings[device_key] = object()
        hass = FakeHass()
        identifier = f"sender:rf-gateway-433:{device_key}"
        device = SimpleNamespace(
            identifiers={("ha_signalduino", identifier)},
            id="device-id",
        )

        self.assertTrue(await self.integration.async_remove_config_entry_device(
            hass, entry, device
        ))
        self.assertNotIn(device_key, entry.options["approved_devices"])
        self.assertNotIn(device_key, entry.runtime_data.payload_readings)
        self.assertTrue(any(
            event.data["activity"] == "sender_removed" for event in hass.bus.events
        ))

    async def test_config_entry_migration_preserves_custom_whitelist(self):
        entry = FakeEntry()
        entry.version = 2
        entry.options = {
            **entry.options,
            "options_schema_version": 2,
            "protocol_whitelist": ["3", "204"],
        }
        hass = FakeHass()

        self.assertTrue(await self.integration.async_migrate_entry(hass, entry))
        self.assertEqual(entry.version, 4)
        self.assertEqual(entry.options["options_schema_version"], 4)
        self.assertEqual(entry.options["protocol_whitelist"], ["3", "204"])

    async def test_config_entry_migration_enables_wh31_for_v030_defaults(self):
        entry = FakeEntry()
        entry.version = 2
        entry.options = {
            **entry.options,
            "options_schema_version": 2,
            "protocol_whitelist": ["0.1", "3", "32.1", "41", "204"],
        }
        hass = FakeHass()

        self.assertTrue(await self.integration.async_migrate_entry(hass, entry))
        self.assertEqual(
            entry.options["protocol_whitelist"],
            ["0.1", "3", "32.1", "41"],
        )

    async def test_config_entry_migration_rejects_unsupported_version(self):
        entry = FakeEntry()
        entry.version = 1

        self.assertFalse(
            await self.integration.async_migrate_entry(FakeHass(), entry)
        )

    async def test_config_entry_migration_enables_205_for_v040_defaults(self):
        entry = FakeEntry()
        entry.version = 3
        entry.options = {
            **entry.options,
            "options_schema_version": 3,
            "protocol_whitelist": ["0.1", "3", "32.1", "41", "125", "204"],
        }
        hass = FakeHass()

        self.assertTrue(await self.integration.async_migrate_entry(hass, entry))
        self.assertEqual(entry.version, 4)
        self.assertEqual(
            entry.options["protocol_whitelist"],
            ["0.1", "3", "32.1", "41"],
        )

    async def test_config_flow_creates_complete_current_options(self):
        from importlib import import_module

        flows = import_module(f"{PACKAGE}.config_flow")
        flow = flows.SignalDuinoConfigFlow()
        flow.hass = FakeHass()

        result = await flow.async_step_user({
            "source_id": "rf-gateway-433",
            "gateway_frequency_hz": 433_920_000,
            "gateway_can_receive": True,
            "gateway_can_transmit": False,
        })

        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(result["title"], "HA SignalDuino (rf-gateway-433)")
        self.assertEqual(result["options"]["options_schema_version"], 4)
        self.assertEqual(result["options"]["pending_devices"], {})
        self.assertEqual(result["options"]["approved_devices"], {})
        self.assertEqual(result["data"]["gateway_frequency_hz"], 433_920_000)
        self.assertEqual(
            result["options"]["protocol_whitelist"],
            ["0.1", "3", "32.1", "41"],
        )
        self.assertEqual(flow.unique_id, "rf-gateway-433")

    async def test_incompatible_contract_updates_gateway_diagnostics(self):
        from importlib import import_module

        entry = FakeEntry()
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        hass = FakeHass()
        event_platform = import_module(f"{PACKAGE}.event")
        await event_platform.async_setup_entry(hass, entry, lambda entities: None)

        hass.bus.async_fire("esphome.signalduino_ms", {
            "source_id": "rf-gateway-433",
            "message_type": "MS",
            "gateway_frequency_hz": 433_920_000,
            "signalduino_contract_version": 2,
            "message": "MS;P0=300;D=01;CP=0;SP=-1;",
        })

        self.assertEqual(
            entry.runtime_data.rf_diagnostics["status"],
            "contract_incompatible",
        )
        self.assertEqual(
            entry.runtime_data.rf_diagnostics["contract_version"],
            2,
        )
        self.assertEqual(
            entry.runtime_data.rf_diagnostics["last_error"],
            "unsupported_contract_version",
        )

    async def test_legacy_contract_is_diagnosed_as_compatible(self):
        from importlib import import_module

        entry = FakeEntry()
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        hass = FakeHass()
        event_platform = import_module(f"{PACKAGE}.event")
        await event_platform.async_setup_entry(hass, entry, lambda entities: None)

        hass.bus.async_fire("esphome.signalduino_ms", {
            "source_id": "rf-gateway-433",
            "message_type": "MS",
            "gateway_frequency_hz": 433_920_000,
            "message": "MS;P0=300;D=01;CP=0;SP=-1;",
        })

        self.assertEqual(
            entry.runtime_data.rf_diagnostics["contract_version"],
            "legacy",
        )
        self.assertEqual(
            entry.runtime_data.rf_diagnostics["contract_status"],
            "legacy_compatible",
        )

    async def test_incompatible_component_is_diagnosed_separately(self):
        from importlib import import_module

        entry = FakeEntry()
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        hass = FakeHass()
        event_platform = import_module(f"{PACKAGE}.event")
        await event_platform.async_setup_entry(hass, entry, lambda entities: None)

        hass.bus.async_fire("esphome.signalduino_ms", {
            "source_id": "rf-gateway-433",
            "message_type": "MS",
            "gateway_frequency_hz": 433_920_000,
            "signalduino_contract_version": 1,
            "message": "MS;P0=300;D=01;CP=0;SP=-1;CV=2;",
        })

        self.assertEqual(
            entry.runtime_data.rf_diagnostics["component_version"],
            2,
        )
        self.assertEqual(
            entry.runtime_data.rf_diagnostics["last_error"],
            "unsupported_component_version",
        )

    async def test_options_filter_protocols_by_gateway_frequency(self):
        from importlib import import_module

        flows = import_module(f"{PACKAGE}.config_flow")
        entry = FakeEntry(options={
            "options_schema_version": 4,
            "protocol_whitelist": ["3", "32.1", "41", "125", "204"],
            "learning_duration": 30,
            "pending_devices": {},
            "approved_devices": {},
        })
        flow = flows.SignalDuinoOptionsFlow()
        flow.hass = FakeHass()
        flow.config_entry = entry

        result = await flow.async_step_init()
        protocol_selector = next(
            validator
            for marker, validator in result["data_schema"].schema.items()
            if marker.schema == "protocol_whitelist"
        )
        self.assertEqual(
            [option["value"] for option in protocol_selector.config["options"]],
            ["32.1", "3", "41", "0.4", "0.1", "0"],
        )
        marker = next(
            marker
            for marker in result["data_schema"].schema
            if marker.schema == "protocol_whitelist"
        )
        self.assertEqual(marker.default(), ["3", "32.1", "41"])

        result = await flow.async_step_init({
            "protocol_whitelist": ["204"],
            "learning_duration": 30,
        })
        self.assertEqual(result["type"], "form")
        self.assertEqual(
            result["errors"],
            {"protocol_whitelist": "unsupported_protocol"},
        )

    async def test_868_gateway_defaults_only_include_868_protocols(self):
        from importlib import import_module

        flows = import_module(f"{PACKAGE}.config_flow")
        flow = flows.SignalDuinoConfigFlow()
        flow.hass = FakeHass()
        result = await flow.async_step_user({
            "source_id": "rf-gateway-868",
            "gateway_frequency_hz": 868_350_000,
            "gateway_can_receive": True,
            "gateway_can_transmit": False,
        })

        self.assertEqual(
            result["options"]["protocol_whitelist"],
            ["125", "204", "205"],
        )

    async def test_config_flow_frequency_is_a_supported_selection(self):
        from importlib import import_module

        flows = import_module(f"{PACKAGE}.config_flow")
        schema = flows.SignalDuinoConfigFlow._schema()
        frequency_selector = next(
            validator
            for marker, validator in schema.schema.items()
            if marker.schema == "gateway_frequency_hz"
        )

        self.assertEqual(
            [option["value"] for option in frequency_selector.config["options"]],
            ["433920000", "868350000"],
        )

        flow = flows.SignalDuinoConfigFlow()
        flow.hass = FakeHass()
        result = await flow.async_step_user({
            "source_id": "rf-gateway-unknown",
            "gateway_frequency_hz": "315000000",
            "gateway_can_receive": True,
            "gateway_can_transmit": False,
        })

        self.assertEqual(result["type"], "form")
        self.assertEqual(
            result["errors"],
            {"gateway_frequency_hz": "invalid_gateway_frequency"},
        )

    async def test_weather_0_1_event_updates_live_entities(self):
        from importlib import import_module

        message = (
            "MS;P0=425;P1=-9588;P2=-4578;P3=-2022;"
            "D=0102030302020303020203020203030303030302020202030203020203"
            "0102030302020303020203020203030303030302020202030203020203"
            "0102030302020303020203020203030303030302020202030203020203"
            "0102030302020303020203020203030303030302020202030203020203"
            "01020303;CP=0;SP=1;O;"
        )
        bits = "1001100110110000001111010110"
        device_key = "weather0.1_P0.1#Mebus:9B"
        device = {
            "protocol_id": "0.1",
            "encoding": "weather0.1",
            "address": "P0.1#Mebus:9B",
            "command": bits,
            "raw_bits": bits,
            "name": "Patio",
            "role": "weather",
            "area_id": None,
        }
        entry = FakeEntry(approved={device_key: device})
        entry.options["approved_devices"] = {device_key: device}
        entry.options["protocol_whitelist"] = ["0.1"]
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        hass = FakeHass()
        produced = []

        event_platform = import_module(f"{PACKAGE}.event")
        sensor_platform = import_module(f"{PACKAGE}.sensor")
        await event_platform.async_setup_entry(hass, entry, lambda entities: None)
        await sensor_platform.async_setup_entry(
            hass, entry, lambda entities: produced.extend(entities)
        )
        weather_entities = [entity for entity in produced if hasattr(entity, "_device_key")]
        for entity in weather_entities:
            entity.hass = hass
            entity.state_writes = 0
            await entity.async_added_to_hass()

        hass.bus.async_fire("esphome.signalduino_ms", {
            "source_id": "rf-gateway-433",
            "message_type": "MS",
            "gateway_frequency_hz": 433_920_000,
            "message": message,
        })

        self.assertIn(device_key, entry.runtime_data.payload_readings)
        self.assertEqual(len(weather_entities), 2)
        self.assertTrue(all(entity.state_writes >= 1 for entity in weather_entities))
        values = {entity._kind: entity.native_value for entity in weather_entities}
        self.assertEqual(values["temperature"], 6.1)
        self.assertNotIn("humidity", values)
        self.assertEqual(values["battery"], "ok")

    async def test_gateway_service_device_cannot_be_removed(self):
        entry = FakeEntry()
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        hass = FakeHass()
        device = SimpleNamespace(
            identifiers={("ha_signalduino", "gateway_rf-gateway-433")},
            id="gateway-device-id",
        )
        original_options = dict(entry.options)

        self.assertFalse(await self.integration.async_remove_config_entry_device(
            hass, entry, device
        ))
        self.assertEqual(entry.options, original_options)
        self.assertFalse(hass.config_entries.updated)
        self.assertFalse(hass.bus.events)

    async def test_protocol_204_entities_restore_and_remove_cleanly(self):
        from importlib import import_module

        payload = bytes.fromhex("245067E287410000000100020000008C14")
        bits = "".join(f"{byte:08b}" for byte in payload)
        device_key = "weather204_P204#50"
        approved = {
            device_key: {
                "protocol_id": "204",
                "encoding": "weather204",
                "address": "P204#50",
                "command": bits,
                "raw_bits": bits,
                "name": "Weather station",
                "role": "weather",
                "area_id": None,
            }
        }
        entry = FakeEntry(approved=approved)
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        produced = []
        platform = import_module(f"{PACKAGE}.sensor")

        await platform.async_setup_entry(
            FakeHass(), entry, lambda entities: produced.extend(entities)
        )

        weather_entities = [entity for entity in produced if entity._attr_unique_id.startswith(f"entry-1_{device_key}")]
        self.assertEqual(len(weather_entities), 9)
        for entity in weather_entities:
            entity.hass = FakeHass()
            await entity.async_added_to_hass()
        self.assertEqual(
            {entity._kind: entity.native_value for entity in weather_entities}["temperature"],
            24.7,
        )
        for entity in reversed(weather_entities):
            await entity.async_will_remove_from_hass()
        self.assertFalse(entry.runtime_data.payload_listeners)

    async def test_protocol_125_entities_restore_and_remove_cleanly(self):
        from importlib import import_module

        payload = bytes.fromhex("3024817F1CF565")
        bits = "".join(f"{byte:08b}" for byte in payload)
        device_key = "weather125_P125#24:CH1"
        approved = {
            device_key: {
                "protocol_id": "125",
                "encoding": "weather125",
                "address": "P125#24:CH1",
                "command": bits,
                "raw_bits": bits,
                "name": "WH31 sensor",
                "role": "weather",
                "area_id": None,
            }
        }
        entry = FakeEntry(approved=approved)
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        produced = []
        platform = import_module(f"{PACKAGE}.sensor")

        await platform.async_setup_entry(
            FakeHass(), entry, lambda entities: produced.extend(entities)
        )

        weather_entities = [
            entity
            for entity in produced
            if entity._attr_unique_id.startswith(f"entry-1_{device_key}")
        ]
        self.assertEqual(len(weather_entities), 3)
        for entity in weather_entities:
            entity.hass = FakeHass()
            await entity.async_added_to_hass()
        values = {entity._kind: entity.native_value for entity in weather_entities}
        self.assertEqual(values["temperature"], -1.7)
        self.assertEqual(values["humidity"], 28)
        self.assertEqual(values["battery"], "ok")
        self.assertTrue(
            all(
                entity.extra_state_attributes["model"] == "WH31/DP50"
                and entity.extra_state_attributes["channel"] == 1
                and entity._attr_device_info.model.endswith("channel 1")
                for entity in weather_entities
            )
        )
        for entity in reversed(weather_entities):
            await entity.async_will_remove_from_hass()
        self.assertFalse(entry.runtime_data.payload_listeners)

    async def test_protocol_205_entities_restore_and_remove_cleanly(self):
        from importlib import import_module

        payload = bytes.fromhex("E23A874127101B")
        bits = "".join(f"{byte:08b}" for byte in payload)
        device_key = "weather205_P205#23"
        approved = {
            device_key: {
                "protocol_id": "205",
                "encoding": "weather205",
                "address": "P205#23",
                "command": bits,
                "raw_bits": bits,
                "name": "WH25 sensor",
                "role": "weather",
                "area_id": None,
            }
        }
        entry = FakeEntry(approved=approved)
        entry.runtime_data = self.integration.SignalDuinoRuntimeData()
        produced = []
        platform = import_module(f"{PACKAGE}.sensor")

        await platform.async_setup_entry(
            FakeHass(), entry, lambda entities: produced.extend(entities)
        )

        weather_entities = [
            entity
            for entity in produced
            if entity._attr_unique_id.startswith(f"entry-1_{device_key}")
        ]
        self.assertEqual(len(weather_entities), 4)
        for entity in weather_entities:
            entity.hass = FakeHass()
            await entity.async_added_to_hass()
        values = {entity._kind: entity.native_value for entity in weather_entities}
        self.assertEqual(values["temperature"], 24.7)
        self.assertEqual(values["humidity"], 65)
        self.assertEqual(values["pressure"], 1000.0)
        self.assertEqual(values["battery"], "ok")
        self.assertTrue(
            all(
                entity.extra_state_attributes["model"] == "WH25/WH32B"
                for entity in weather_entities
            )
        )
        for entity in reversed(weather_entities):
            await entity.async_will_remove_from_hass()
        self.assertFalse(entry.runtime_data.payload_listeners)

    async def test_protocol_205_learning_approval_and_live_dispatch(self):
        from importlib import import_module

        payload = bytes.fromhex("E23A874127101B")
        bits = "".join(f"{byte:08b}" for byte in payload)
        device_key = "weather205_P205#23"
        entry = FakeEntry(options={
            "options_schema_version": 4,
            "protocol_whitelist": ["205"],
            "learning_duration": 30,
            "pending_devices": {},
            "approved_devices": {},
        })
        entry.data["source_id"] = "rf-gateway-868"
        entry.data["gateway_frequency_hz"] = 868_350_000
        entry.runtime_data = self.integration.SignalDuinoRuntimeData(learning_until=1e12)
        hass = FakeHass()

        event_platform = import_module(f"{PACKAGE}.event")
        await event_platform.async_setup_entry(hass, entry, lambda entities: None)
        event = {
            "source_id": "rf-gateway-868",
            "message_type": "MN",
            "gateway_frequency_hz": 868_350_000,
            "message": f"MN;D={payload.hex().upper()}{'00' * 13};R=18;",
        }
        hass.bus.async_fire("esphome.signalduino_ms", event)

        self.assertIn(device_key, entry.options["pending_devices"])
        candidate = entry.options["pending_devices"][device_key]
        self.assertEqual(candidate["address"], "P205#23")
        self.assertEqual(candidate["raw_bits"], bits)

        flows = import_module(f"{PACKAGE}.config_flow")
        flow = flows.SignalDuinoOptionsFlow()
        flow.hass = hass
        flow.config_entry = entry
        flow._draft_options = dict(entry.options)
        flow._selected_candidate = device_key
        flow._candidate = candidate
        result = await flow.async_step_confirm_device({
            "approve_candidate": True,
            "device_name": "Indoor weather",
            "role": "weather",
            "area_id": "living_room",
        })
        entry.options = result["data"]

        produced = []
        sensor_platform = import_module(f"{PACKAGE}.sensor")
        await sensor_platform.async_setup_entry(
            hass, entry, lambda entities: produced.extend(entities)
        )
        weather_entities = [entity for entity in produced if hasattr(entity, "_device_key")]
        self.assertEqual(len(weather_entities), 4)
        for entity in weather_entities:
            entity.hass = hass
            entity.state_writes = 0
            await entity.async_added_to_hass()

        hass.bus.async_fire("esphome.signalduino_ms", event)
        values = {entity._kind: entity.native_value for entity in weather_entities}
        self.assertEqual(values["temperature"], 24.7)
        self.assertEqual(values["humidity"], 65)
        self.assertEqual(values["pressure"], 1000.0)
        self.assertEqual(values["battery"], "ok")

    async def test_protocol_125_learning_approval_and_live_dispatch(self):
        from importlib import import_module

        payload = bytes.fromhex("30248A272C78A9")
        bits = "".join(f"{byte:08b}" for byte in payload)
        device_key = "weather125_P125#24:CH1"
        entry = FakeEntry(options={
            "options_schema_version": 4,
            "protocol_whitelist": ["125"],
            "learning_duration": 30,
            "pending_devices": {},
            "approved_devices": {},
        })
        entry.data["source_id"] = "rf-gateway-868"
        entry.data["gateway_frequency_hz"] = 868_350_000
        entry.runtime_data = self.integration.SignalDuinoRuntimeData(learning_until=1e12)
        hass = FakeHass()

        event_platform = import_module(f"{PACKAGE}.event")
        await event_platform.async_setup_entry(hass, entry, lambda entities: None)
        event = {
            "source_id": "rf-gateway-868",
            "message_type": "MN",
            "gateway_frequency_hz": 868_350_000,
            "message": f"MN;D={payload.hex().upper()}{'00' * 13};R=24;",
        }
        hass.bus.async_fire("esphome.signalduino_ms", event)

        self.assertIn(device_key, entry.options["pending_devices"])
        self.assertNotIn(device_key, entry.options["approved_devices"])
        candidate = entry.options["pending_devices"][device_key]
        self.assertEqual(candidate["address"], "P125#24:CH1")
        self.assertEqual(candidate["raw_bits"], bits)

        flows = import_module(f"{PACKAGE}.config_flow")
        flow = flows.SignalDuinoOptionsFlow()
        flow.hass = hass
        flow.config_entry = entry
        flow._draft_options = dict(entry.options)
        flow._selected_candidate = device_key
        flow._candidate = candidate
        result = await flow.async_step_confirm_device({
            "approve_candidate": True,
            "device_name": "Greenhouse sensor",
            "role": "weather",
            "area_id": "greenhouse",
        })
        entry.options = result["data"]

        produced = []
        sensor_platform = import_module(f"{PACKAGE}.sensor")
        await sensor_platform.async_setup_entry(
            hass, entry, lambda entities: produced.extend(entities)
        )
        weather_entities = [entity for entity in produced if hasattr(entity, "_device_key")]
        self.assertEqual(len(weather_entities), 3)
        for entity in weather_entities:
            entity.hass = hass
            entity.state_writes = 0
            await entity.async_added_to_hass()

        live_payload = bytes.fromhex("3024817F1CF565")
        hass.bus.async_fire("esphome.signalduino_ms", {
            **event,
            "message": f"MN;D={live_payload.hex().upper()}{'00' * 13};R=18;",
        })
        values = {entity._kind: entity.native_value for entity in weather_entities}
        self.assertEqual(values["temperature"], -1.7)
        self.assertEqual(values["humidity"], 28)
        self.assertEqual(values["battery"], "ok")

    async def test_protocol_204_learning_approval_and_removal(self):
        from importlib import import_module

        payload = bytes.fromhex("245067E287410000000100020000008C14")
        bits = "".join(f"{byte:08b}" for byte in payload)
        device_key = "weather204_P204#50"
        entry = FakeEntry(options={
            "options_schema_version": 4,
            "protocol_whitelist": ["204"],
            "learning_duration": 30,
            "pending_devices": {},
            "approved_devices": {},
        })
        entry.data["source_id"] = "rf-gateway-868"
        entry.data["gateway_frequency_hz"] = 868_350_000
        entry.runtime_data = self.integration.SignalDuinoRuntimeData(learning_until=1e12)
        hass = FakeHass()

        event_platform = import_module(f"{PACKAGE}.event")
        await event_platform.async_setup_entry(hass, entry, lambda entities: None)
        hass.bus.async_fire("esphome.signalduino_ms", {
            "source_id": "rf-gateway-868",
            "message_type": "MN",
            "gateway_frequency_hz": 868_350_000,
            "message": f"MN;D={payload.hex().upper()};R=71;",
        })

        self.assertIn(device_key, entry.options["pending_devices"])
        self.assertNotIn(device_key, entry.options["approved_devices"])
        candidate = entry.options["pending_devices"][device_key]
        self.assertEqual(candidate["address"], "P204#50")
        self.assertEqual(candidate["raw_bits"], bits)

        flows = import_module(f"{PACKAGE}.config_flow")
        flow = flows.SignalDuinoOptionsFlow()
        flow.hass = hass
        flow.config_entry = entry
        flow._draft_options = dict(entry.options)
        flow._selected_candidate = device_key
        flow._candidate = candidate
        result = await flow.async_step_confirm_device({
            "approve_candidate": True,
            "device_name": "Roof weather station",
            "role": "weather",
            "area_id": "roof",
        })
        entry.options = result["data"]

        approved = entry.options["approved_devices"][device_key]
        self.assertEqual(approved["role"], "weather")
        self.assertEqual(approved["area_id"], "roof")

        produced = []
        sensor_platform = import_module(f"{PACKAGE}.sensor")
        await sensor_platform.async_setup_entry(
            hass, entry, lambda entities: produced.extend(entities)
        )
        weather_entities = [entity for entity in produced if hasattr(entity, "_device_key")]
        self.assertEqual(len(weather_entities), 9)

        entry.runtime_data.payload_readings[device_key] = object()
        device = SimpleNamespace(
            identifiers={("ha_signalduino", f"sender:rf-gateway-868:{device_key}")},
            id="weather-device-id",
        )
        self.assertTrue(await self.integration.async_remove_config_entry_device(
            hass, entry, device
        ))
        self.assertNotIn(device_key, entry.options["approved_devices"])
        self.assertNotIn(device_key, entry.runtime_data.payload_readings)
