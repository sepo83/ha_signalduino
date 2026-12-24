"""Tests for protocol and learning-mode metadata."""

import unittest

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


if __name__ == "__main__":
    unittest.main()
