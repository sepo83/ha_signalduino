"""Tests for protocol and learning-mode metadata."""

import unittest

from device_options import approve_pending_device, remove_approved_device
from protocols import (
    DEFAULT_PROTOCOL_IDS,
    format_frame_address,
    learning_is_active,
    protocol_id_for_encoding,
    protocol_name_for_id,
    roles_for_encoding,
)


class LearningMetadataTests(unittest.TestCase):
    def test_protocol_mapping_for_supported_decoders(self) -> None:
        self.assertEqual(protocol_id_for_encoding("ev1527"), "3")
        self.assertEqual(protocol_id_for_encoding("pt2262"), "3")
        self.assertEqual(protocol_id_for_encoding("doorbell32.1"), "32.1")
        self.assertEqual(protocol_id_for_encoding("doorbell41"), "41")
        self.assertEqual(protocol_id_for_encoding("weather0.1"), "0.1")
        self.assertEqual(protocol_id_for_encoding("weather0.4"), "0.4")
        self.assertEqual(protocol_id_for_encoding("doorbell"), "0")

    def test_learning_window_boundaries(self) -> None:
        self.assertTrue(learning_is_active({"learning_until": 11.0}, 10.0))
        self.assertFalse(learning_is_active({"learning_until": 10.0}, 10.0))
        self.assertFalse(learning_is_active({}, 10.0))

    def test_ev1527_address_is_formatted_as_fhem_hex(self) -> None:
        address_bits = f"{int('371BA', 16):020b}"
        self.assertEqual(format_frame_address("ev1527", address_bits), "371BA")

    def test_generic_protocol_is_not_enabled_by_default(self) -> None:
        self.assertNotIn("0", DEFAULT_PROTOCOL_IDS)
        self.assertEqual(DEFAULT_PROTOCOL_IDS, ("3", "32.1", "41"))

    def test_protocol_names_are_user_facing(self) -> None:
        self.assertEqual(protocol_name_for_id("3"), "ITv1 / EV1527 / PT2262")
        self.assertEqual(protocol_name_for_id("32.1"), "FreeTec PE-6946 doorbell")
        self.assertIn("Unbekannt", protocol_name_for_id("999"))

    def test_weather_protocols_only_offer_weather_sensor_role(self) -> None:
        self.assertEqual(
            roles_for_encoding("weather0.1"), {"weather": "Weather sensor"}
        )
        self.assertEqual(
            roles_for_encoding("weather0.4"), {"weather": "Weather sensor"}
        )
        self.assertNotIn("weather", roles_for_encoding("ev1527"))

    def test_deleted_weather_sensor_can_be_relearned_and_reapproved(self) -> None:
        device_key = "weather0.1_P0.1#10011001"
        candidate = {
            "protocol_id": "0.1",
            "encoding": "weather0.1",
            "address": "P0.1#10011001",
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


if __name__ == "__main__":
    unittest.main()
