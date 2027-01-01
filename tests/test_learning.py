"""Tests for protocol and learning-mode metadata."""

import ast
from pathlib import Path
import unittest

from ha_signalduino.device_options import (
    approve_pending_device,
    gateway_device_identifier,
    gateway_service_device_identifier,
    matching_approved_device_key,
    platform_reload_signature,
    removable_device_key,
    remove_approved_device,
)
from ha_signalduino.diagnostics import (
    config_entry_diagnostics,
    reception_diagnostics,
    reception_diagnostics_dict,
)
from ha_signalduino.learning import (
    expire_learning,
    process_decoded_frame,
    start_learning,
    stop_learning,
)
from ha_signalduino.models import DecodedFrame, SignalDuinoRuntimeData
from ha_signalduino.protocols import (
    DEFAULT_PROTOCOL_IDS,
    PROTOCOL_REGISTRY,
    LEARNING_DURATIONS,
    format_frame_address,
    learning_is_active,
    protocol_id_for_encoding,
    protocol_name_for_id,
    protocol_spec_for_id,
    roles_for_encoding,
    localized_protocols,
)


class LearningMetadataTests(unittest.TestCase):
    def test_weather_entities_initialize_stored_area(self) -> None:
        source_path = Path(__file__).parents[1] / "entities" / "weather.py"
        module = ast.parse(source_path.read_text(encoding="utf-8"))
        weather_class = next(
            node
            for node in module.body
            if isinstance(node, ast.ClassDef) and node.name == "Weather0_1Sensor"
        )
        constructor = next(
            node
            for node in weather_class.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "__init__"
        )
        assigned_attributes = {
            target.attr
            for node in ast.walk(constructor)
            if isinstance(node, (ast.Assign, ast.AnnAssign))
            for target in (
                node.targets
                if isinstance(node, ast.Assign)
                else [node.target]
            )
            if isinstance(target, ast.Attribute)
            and isinstance(target.value, ast.Name)
            and target.value.id == "self"
        }

        self.assertIn("_area_id", assigned_attributes)

    def test_protocol_mapping_for_supported_decoders(self) -> None:
        self.assertEqual(protocol_id_for_encoding("ev1527"), "3")
        self.assertEqual(protocol_id_for_encoding("pt2262"), "3")
        self.assertEqual(protocol_id_for_encoding("doorbell32.1"), "32.1")
        self.assertEqual(protocol_id_for_encoding("doorbell41"), "41")
        self.assertEqual(protocol_id_for_encoding("weather0.1"), "0.1")
        self.assertEqual(protocol_id_for_encoding("weather0.4"), "0.4")
        self.assertEqual(protocol_id_for_encoding("weather125"), "125")
        self.assertEqual(protocol_id_for_encoding("weather204"), "204")
        self.assertEqual(protocol_id_for_encoding("weather205"), "205")
        self.assertEqual(protocol_id_for_encoding("doorbell"), "0")

    def test_learning_window_boundaries(self) -> None:
        self.assertTrue(learning_is_active({"learning_until": 11.0}, 10.0))
        self.assertFalse(learning_is_active({"learning_until": 10.0}, 10.0))
        self.assertFalse(learning_is_active({}, 10.0))
        self.assertTrue(learning_is_active(SignalDuinoRuntimeData(learning_until=11.0), 10.0))

    def test_ev1527_address_is_formatted_as_fhem_hex(self) -> None:
        address_bits = f"{int('371BA', 16):020b}"
        self.assertEqual(format_frame_address("ev1527", address_bits), "371BA")

    def test_generic_protocol_is_not_enabled_by_default(self) -> None:
        self.assertNotIn("0", DEFAULT_PROTOCOL_IDS)
        self.assertEqual(
            DEFAULT_PROTOCOL_IDS,
            ("0.1", "3", "32.1", "41", "125", "204", "205"),
        )

    def test_protocol_names_are_user_facing(self) -> None:
        self.assertEqual(protocol_name_for_id("3"), "ITv1 / EV1527 / PT2262")
        self.assertEqual(protocol_name_for_id("32.1"), "FreeTec PE-6946 doorbell")
        self.assertIn("Unknown", protocol_name_for_id("999"))

    def test_protocol_registry_drives_defaults_and_decoder_metadata(self) -> None:
        self.assertEqual(
            tuple(PROTOCOL_REGISTRY),
            ("0", "0.1", "0.4", "3", "32.1", "41", "125", "204", "205"),
        )
        self.assertEqual(
            tuple(spec.id for spec in PROTOCOL_REGISTRY.values() if spec.enabled_by_default),
            DEFAULT_PROTOCOL_IDS,
        )
        spec = protocol_spec_for_id("0.4")
        self.assertIsNotNone(spec)
        assert spec is not None
        self.assertIn(433_920_000, spec.known_freqs_hz)
        self.assertIn("weather0.4", spec.encodings)
        self.assertFalse(spec.enabled_by_default)
        self.assertEqual(roles_for_encoding("weather0.4"), {"weather": "Weather sensor"})

        weather_0_1 = protocol_spec_for_id("0.1")
        self.assertIsNotNone(weather_0_1)
        assert weather_0_1 is not None
        self.assertTrue(weather_0_1.enabled_by_default)

        weather_204 = protocol_spec_for_id("204")
        self.assertIsNotNone(weather_204)
        assert weather_204 is not None
        self.assertEqual(weather_204.development_status, "stable")
        self.assertTrue(weather_204.enabled_by_default)

        weather_125 = protocol_spec_for_id("125")
        self.assertIsNotNone(weather_125)
        assert weather_125 is not None
        self.assertEqual(weather_125.development_status, "stable")
        self.assertTrue(weather_125.enabled_by_default)
        for spec in PROTOCOL_REGISTRY.values():
            if spec.payload_decoder is not None:
                self.assertTrue(spec.payload_entities, spec.id)

        self.assertEqual(tuple(localized_protocols("en")), tuple(PROTOCOL_REGISTRY))
        self.assertEqual(localized_protocols("de")["41"], "Funkklingel (Elro / Kangtai / Unitec)")
        self.assertEqual(
            set(localized_protocols("en", 868_350_000)),
            {"125", "204", "205"},
        )
        self.assertEqual(
            set(localized_protocols("en", 433_920_000)),
            {"0", "0.1", "0.4", "3", "32.1", "41"},
        )

    def test_weather_protocols_only_offer_weather_sensor_role(self) -> None:
        self.assertEqual(
            roles_for_encoding("weather0.1"), {"weather": "Weather sensor"}
        )
        self.assertEqual(
            roles_for_encoding("weather0.4"), {"weather": "Weather sensor"}
        )
        self.assertEqual(
            roles_for_encoding("weather125"), {"weather": "Weather sensor"}
        )
        self.assertEqual(
            roles_for_encoding("weather204"), {"weather": "Weather sensor"}
        )
        self.assertEqual(
            roles_for_encoding("weather205"), {"weather": "Weather sensor"}
        )
        self.assertNotIn("weather", roles_for_encoding("ev1527"))

    def test_deleted_weather_sensor_can_be_relearned_and_reapproved(self) -> None:
        device_key = "weather0.1_P0.1#Mebus:9B"
        candidate = {
            "protocol_id": "0.1",
            "encoding": "weather0.1",
            "address": "P0.1#Mebus:9B",
            "command": "1001100110110000001111010110",
            "raw_bits": "1001100110110000001111010110",
            "name": None,
            "role": None,
            "area_id": None,
        }
        approved = approve_pending_device(
            {"pending_devices": {device_key: candidate}},
            device_key,
            candidate,
            "Wetter",
            "weather",
            None,
        )

        removed, old_device = remove_approved_device(approved, device_key)
        self.assertIsNotNone(old_device)
        self.assertNotIn(device_key, removed["approved_devices"])
        self.assertNotIn(device_key, removed["pending_devices"])

        relearned = {
            **removed,
            "pending_devices": {device_key: candidate},
        }
        reapproved = approve_pending_device(
            relearned,
            device_key,
            candidate,
            "Wetter neu",
            "weather",
            "outside",
        )
        self.assertNotIn(device_key, reapproved["pending_devices"])
        self.assertEqual(
            reapproved["approved_devices"][device_key]["raw_bits"],
            candidate["raw_bits"],
        )
        self.assertEqual(
            reapproved["approved_devices"][device_key]["role"], "weather"
        )

    def test_rf_diagnostics_expose_frame_quality_and_errors(self) -> None:
        malformed = reception_diagnostics_dict("not an ms frame")
        self.assertEqual(malformed["status"], "malformed")
        self.assertEqual(malformed["quality"], 0)

        message = (
            "MS;P0=425;P1=-9585;P2=-2023;P3=-4578;"
            f"D={'01' * 24};CP=0;SP=1;"
        )
        decoded = reception_diagnostics_dict(message)
        self.assertTrue(decoded["sync_found"])
        self.assertEqual(decoded["pulse_count"], 48)
        self.assertEqual(decoded["quality"], 100)
        self.assertEqual(decoded["quality_basis"], "frame_structure")

        no_sync = reception_diagnostics_dict(
            message.replace("SP=1", "SP=-1") + "O;"
        )
        self.assertFalse(no_sync["sync_found"])
        self.assertEqual(no_sync["status"], "decode_failed")
        self.assertTrue(no_sync["overflow"])

        typed = reception_diagnostics(message)
        self.assertEqual(typed.as_dict(), decoded)

    def test_mn_diagnostics_are_not_reported_as_malformed_ms_data(self) -> None:
        diagnostics = reception_diagnostics_dict(
            "MN;D=245067E287410000000100020000008C14;"
        )

        self.assertEqual(diagnostics["status"], "ok")
        self.assertIsNone(diagnostics["last_error"])
        self.assertIsNone(diagnostics["quality"])
        self.assertEqual(diagnostics["quality_basis"], "fifo_packet")

    def test_gateway_cannot_be_removed_but_scoped_sender_can(self) -> None:
        device_key = "weather0.1_P0.1#Mebus:9B"
        approved = {device_key: {"name": "Wetter"}}

        self.assertIsNone(
            removable_device_key(
                approved,
                {("ha_signalduino", "gateway_rf-gateway-433")},
                "ha_signalduino",
                "rf-gateway-433",
            )
        )
        self.assertIsNone(
            removable_device_key(
                approved,
                {("ha_signalduino", device_key)},
                "ha_signalduino",
                "rf-gateway-433",
            )
        )
        first_gateway_id = gateway_device_identifier("rf-gateway-433", device_key)
        second_gateway_id = gateway_device_identifier("rf-gateway-868", device_key)
        self.assertEqual(
            removable_device_key(
                approved,
                {("ha_signalduino", first_gateway_id)},
                "ha_signalduino",
                "rf-gateway-433",
            ),
            device_key,
        )
        self.assertNotEqual(first_gateway_id, second_gateway_id)
        self.assertNotEqual(
            gateway_service_device_identifier("rf-gateway-433"),
            gateway_service_device_identifier("rf-gateway-868"),
        )
        self.assertNotEqual(
            gateway_service_device_identifier("rf-gateway-433"), first_gateway_id
        )

    def test_matching_approved_device_key(self) -> None:
        device_key = "weather0.1_P0.1#Mebus:9B"
        approved = {device_key: {"name": "Wetter"}}

        self.assertEqual(matching_approved_device_key(approved, device_key), device_key)
        self.assertIsNone(
            matching_approved_device_key(approved, "weather0.1_unknown")
        )

    def test_learning_runtime_transitions_notify_listeners_once(self) -> None:
        runtime = SignalDuinoRuntimeData()
        notifications = []
        runtime.learning_listeners.add(lambda: notifications.append("changed"))

        self.assertEqual(start_learning(runtime, 30, 10), 40)
        self.assertFalse(expire_learning(runtime, 39))
        self.assertTrue(expire_learning(runtime, 40))
        self.assertFalse(stop_learning(runtime))
        self.assertEqual(notifications, ["changed", "changed"])

    def test_unknown_frame_is_candidate_only_during_learning(self) -> None:
        frame = DecodedFrame(
            protocol_id="3",
            encoding="ev1527",
            bits="0" * 24,
            address="0" * 20,
            command="0000",
        )
        options = {"approved_devices": {}, "pending_devices": {}}

        ignored = process_decoded_frame(
            frame, options, SignalDuinoRuntimeData(), 10
        )
        self.assertEqual(ignored.disposition, "ignored")

        runtime = SignalDuinoRuntimeData(learning_until=20)
        candidate = process_decoded_frame(frame, options, runtime, 10)
        self.assertEqual(candidate.disposition, "candidate")
        self.assertTrue(candidate.is_new_candidate)
        assert candidate.updated_options is not None
        self.assertIn(frame.device_key, candidate.updated_options["pending_devices"])

        repeated = process_decoded_frame(
            frame, candidate.updated_options, runtime, 11
        )
        self.assertEqual(repeated.disposition, "candidate")
        self.assertFalse(repeated.is_new_candidate)

    def test_learning_burst_retains_multiple_new_candidates(self) -> None:
        runtime = SignalDuinoRuntimeData(learning_until=20)
        options = {"approved_devices": {}, "pending_devices": {}}
        frames = (
            DecodedFrame(
                protocol_id="3",
                encoding="ev1527",
                bits="0" * 24,
                address="0" * 20,
                command="0000",
            ),
            DecodedFrame(
                protocol_id="41",
                encoding="doorbell41",
                bits="1" * 32,
                address="1" * 16,
                command="1" * 16,
            ),
        )

        for frame in frames:
            decision = process_decoded_frame(frame, options, runtime, 10)
            self.assertEqual(decision.disposition, "candidate")
            self.assertTrue(decision.is_new_candidate)
            assert decision.updated_options is not None
            options = decision.updated_options

        self.assertEqual(set(options["pending_devices"]), {
            frame.device_key for frame in frames
        })

        source_path = Path(__file__).parents[1] / "event.py"
        module = ast.parse(source_path.read_text(encoding="utf-8"))
        option_advances = [
            node
            for node in ast.walk(module)
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "options"
                    for target in node.targets)
            and isinstance(node.value, ast.Attribute)
            and node.value.attr == "updated_options"
        ]
        self.assertTrue(
            option_advances,
            "event handling must advance options after each candidate",
        )

    def test_receive_disabled_gateway_has_no_receive_entities_or_listener(self) -> None:
        init_path = Path(__file__).parents[1] / "__init__.py"
        init_module = ast.parse(init_path.read_text(encoding="utf-8"))
        platform_helper = next(
            node
            for node in init_module.body
            if isinstance(node, ast.FunctionDef) and node.name == "_entry_platforms"
        )
        event_only_return = any(
            isinstance(node, ast.Return)
            and isinstance(node.value, ast.Tuple)
            and any(
                isinstance(item, ast.Attribute) and item.attr == "EVENT"
                for item in node.value.elts
            )
            for node in ast.walk(platform_helper)
        )
        self.assertTrue(event_only_return)

        event_path = Path(__file__).parents[1] / "event.py"
        event_module = ast.parse(event_path.read_text(encoding="utf-8"))
        setup = next(
            node
            for node in event_module.body
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "async_setup_entry"
        )
        statements = list(enumerate(setup.body))
        guard = next(
            (index, node)
            for index, node in statements
            if isinstance(node, ast.If)
            and any(
                isinstance(child, ast.Attribute) and child.attr == "can_receive"
                for child in ast.walk(node.test)
            )
            and any(isinstance(child, ast.Return) for child in node.body)
        )
        listener_calls = [
            (index, node)
            for index, node in statements
            if any(
                isinstance(child, ast.Attribute)
                and child.attr == "async_listen"
                for child in ast.walk(node)
            )
        ]
        self.assertTrue(listener_calls)
        self.assertLess(guard[0], listener_calls[-1][0])

    def test_sender_approval_emits_exactly_one_activity(self) -> None:
        source_path = Path(__file__).parents[1] / "config_flow.py"
        module = ast.parse(source_path.read_text(encoding="utf-8"))
        confirm = next(
            node
            for node in ast.walk(module)
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "async_step_confirm_device"
        )
        decision = next(
            node
            for node in ast.walk(confirm)
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.Subscript)
            and isinstance(node.test.slice, ast.Name)
            and node.test.slice.id == "CONF_APPROVE_CANDIDATE"
        )

        def activities(branch: list[ast.stmt]) -> list[ast.Call]:
            return [
                node
                for statement in branch
                for node in ast.walk(statement)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "fire_activity"
            ]

        approval_calls = activities(decision.body)
        rejection_calls = activities(decision.orelse)
        self.assertEqual(len(approval_calls), 1)
        self.assertEqual(
            approval_calls[0].args[2].value,
            "sender_approved",
        )
        self.assertEqual(len(rejection_calls), 1)
        self.assertEqual(
            rejection_calls[0].args[2].value,
            "sender_rejected",
        )

    def test_approved_frame_rejects_legacy_persisted_key(self) -> None:
        frame = DecodedFrame(
            protocol_id="0.4",
            encoding="weather0.4",
            bits="01011111" + "0" * 24,
            address="P0.4#01011111",
            command="0" * 32,
        )
        options = {
            "approved_devices": {
                "legacy": {
                    "encoding": "weather0.4",
                    "address": "P0.4#01011111",
                }
            },
            "pending_devices": {},
        }

        decision = process_decoded_frame(
            frame, options, SignalDuinoRuntimeData(), 10
        )

        self.assertEqual(decision.disposition, "ignored")
        self.assertIsNone(decision.matched_device_key)

    def test_reload_signature_is_order_independent(self) -> None:
        approved = {
            "sender": {
                "protocol_id": "3",
                "encoding": "ev1527",
                "address": "1" * 20,
                "command": "0001",
            }
        }
        first = {
            "protocol_whitelist": ["3", "41"],
            "learning_duration": 120,
            "approved_devices": approved,
            "pending_devices": {"candidate": {}},
        }
        second = {
            "pending_devices": {},
            "approved_devices": dict(reversed(tuple(approved.items()))),
            "learning_duration": 120,
            "protocol_whitelist": ["41", "3"],
        }

        self.assertEqual(
            platform_reload_signature("gateway", first),
            platform_reload_signature("gateway", second),
        )
        self.assertNotEqual(
            platform_reload_signature("gateway-a", first),
            platform_reload_signature("gateway-b", first),
        )

    def test_config_entry_diagnostics_redact_rf_identifiers(self) -> None:
        device_key = "ev1527_" + "1010" * 5
        candidate_key = "doorbell41_P41#" + "ABCD"
        diagnostics = config_entry_diagnostics(
            {"source_id": "private-gateway"},
            {
                "protocol_whitelist": ["3"],
                "approved_devices": {
                    device_key: {
                        "protocol_id": "3",
                        "address": "101010",
                        "command": "0101",
                        "raw_bits": "1010100101",
                        "name": "Kitchen",
                    }
                },
                "pending_devices": {
                    candidate_key: {"encoding": "doorbell41"}
                },
            },
            {
                "status": "ok",
                "last_protocol": "3",
                "last_address": "private-address",
                "quality": 100,
            },
        )

        self.assertEqual(
            diagnostics["config_entry"]["data"]["source_id"], "**REDACTED**"
        )
        approved = diagnostics["config_entry"]["options"]["approved_devices"]
        pending = diagnostics["config_entry"]["options"]["pending_devices"]
        self.assertNotIn(device_key, approved)
        self.assertNotIn(candidate_key, pending)
        device = next(iter(approved.values()))
        self.assertEqual(device["address"], "**REDACTED**")
        self.assertEqual(device["protocol_id"], "3")
        self.assertEqual(diagnostics["runtime"]["rf_diagnostics"]["quality"], 100)
        self.assertEqual(
            diagnostics["runtime"]["rf_diagnostics"]["last_address"],
            "**REDACTED**",
        )

    def test_identical_sender_address_is_scoped_per_gateway(self) -> None:
        device_key = "ev1527_" + "1010" * 5
        approved = {device_key: {"encoding": "ev1527", "address": "1010" * 5}}
        first_id = gateway_device_identifier("rf-gateway-433", device_key)
        second_id = gateway_device_identifier("rf-gateway-868", device_key)

        self.assertNotEqual(first_id, second_id)
        self.assertEqual(
            removable_device_key(
                approved,
                {("ha_signalduino", first_id)},
                "ha_signalduino",
                "rf-gateway-433",
            ),
            device_key,
        )
        self.assertIsNone(
            removable_device_key(
                approved,
                {("ha_signalduino", second_id)},
                "ha_signalduino",
                "rf-gateway-433",
            )
        )


if __name__ == "__main__":
    unittest.main()
