"""Tests for typed integration data models."""

import unittest
from ha_signalduino.models import (
    ApprovedDevice,
    CandidateDevice,
    DecodedFrame,
    GatewayConfig,
    MessageType,
    SignalDuinoMessage,
    SignalDuinoRuntimeData,
)


class SignalDuinoModelTests(unittest.TestCase):
    def test_gateway_config_preserves_parallel_gateway_capabilities(self) -> None:
        gateway = GatewayConfig(
            source_id="rf-gateway-868",
            frequency_hz=868_350_000,
            can_receive=True,
            can_transmit=False,
        )

        self.assertEqual(gateway.source_id, "rf-gateway-868")
        self.assertEqual(gateway.frequency_hz, 868_350_000)

    def test_gateway_config_normalizes_entry_data(self) -> None:
        gateway = GatewayConfig.from_dict(
            {
                "source_id": "rf-gateway-868",
                "gateway_frequency_hz": "868350000",
                "gateway_can_receive": True,
                "gateway_can_transmit": True,
            }
        )

        self.assertEqual(gateway.frequency_hz, 868_350_000)
        self.assertTrue(gateway.can_transmit)
        self.assertEqual(
            gateway.as_dict(),
            {
                "source_id": "rf-gateway-868",
                "gateway_frequency_hz": 868_350_000,
                "gateway_can_receive": True,
                "gateway_can_transmit": True,
            },
        )

    def test_invalid_gateway_frequency_remains_optional(self) -> None:
        gateway = GatewayConfig.from_dict(
            {"source_id": "legacy", "gateway_frequency_hz": "invalid"}
        )

        self.assertIsNone(gateway.frequency_hz)

    def test_message_supports_current_and_planned_message_types(self) -> None:
        self.assertEqual(MessageType.MS.value, "MS")
        self.assertEqual(MessageType.MU.value, "MU")
        self.assertEqual(MessageType.MC.value, "MC")

        message = SignalDuinoMessage(
            message_type=MessageType.MS,
            raw="MS;P0=200;D=01;CP=0;SP=-1;O;",
            patterns={0: 200},
            data="01",
            clock_pattern=0,
            sync_pattern=-1,
            overflow=True,
        )
        self.assertTrue(message.overflow)
        self.assertEqual(message.sync_pattern, -1)

    def test_decoded_frame_has_explicit_protocol_and_stable_device_key(self) -> None:
        frame = DecodedFrame(
            protocol_id="3",
            encoding="ev1527",
            bits="0" * 20 + "0011",
            address="0" * 20,
            command="0011",
        )

        self.assertEqual(frame.protocol_id, "3")
        self.assertEqual(frame.device_key, f"ev1527_{frame.address}")

    def test_candidate_and_approved_models_round_trip_legacy_shape(self) -> None:
        persisted_candidate = {
            "protocol_id": "0.4",
            "encoding": "weather0.4",
            "address": "P0.4#01011111",
            "command": "payload",
            "raw_bits": "0" * 32,
            "name": None,
            "role": None,
            "area_id": None,
        }

        candidate = CandidateDevice.from_dict(persisted_candidate)
        self.assertEqual(candidate.as_dict(), persisted_candidate)

        approved = ApprovedDevice.from_dict(
            {**persisted_candidate, "name": "Weather", "role": "weather"}
        )
        self.assertEqual(approved.name, "Weather")
        self.assertEqual(approved.role, "weather")
        self.assertEqual(approved.as_dict()["raw_bits"], "0" * 32)

    def test_runtime_notifies_registered_listeners(self) -> None:
        runtime = SignalDuinoRuntimeData()
        notifications: list[str] = []
        runtime.learning_listeners.add(lambda: notifications.append("learning"))
        runtime.rf_diagnostic_listeners.add(
            lambda: notifications.append("diagnostics")
        )

        runtime.notify_learning_listeners()
        runtime.notify_diagnostic_listeners()

        self.assertCountEqual(notifications, ["learning", "diagnostics"])

    def test_runtime_defaults_are_independent_per_gateway(self) -> None:
        first = SignalDuinoRuntimeData()
        second = SignalDuinoRuntimeData()

        first.weather_readings["sender"] = object()
        first.learning_listeners.add(lambda: None)

        self.assertNotIn("sender", second.weather_readings)
        self.assertFalse(second.learning_listeners)

    def test_runtime_dispatches_decoded_payloads(self) -> None:
        runtime = SignalDuinoRuntimeData()
        observed = []
        runtime.payload_listeners.add(
            lambda device_key, payload: observed.append((device_key, payload))
        )
        payload = object()

        runtime.publish_payload("weather", payload)

        self.assertIs(runtime.payload_readings["weather"], payload)
        self.assertIs(runtime.weather_readings["weather"], payload)
        self.assertEqual(observed, [("weather", payload)])


if __name__ == "__main__":
    unittest.main()
