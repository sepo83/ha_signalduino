"""Tests for protocol-neutral SIGNALduino message parsing."""

import unittest

from itv1 import (
    decode_doorbell41_ms,
    decode_doorbell_ms,
    decode_freetec32_1_ms,
    decode_itv1_ms,
    decode_weather0_1_ms,
    decode_weather0_4_ms,
)
from message import parse_ms_message, parse_signalduino_message
from models import MessageType


class MessageParserTests(unittest.TestCase):
    def test_parses_ms_patterns_data_sync_and_overflow(self) -> None:
        parsed = parse_signalduino_message(
            "MS;P0=425;P1=-9585;P2=-2023;"
            "D=010202;CP=0;SP=1;R=228;O;"
        )

        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertIs(parsed.message_type, MessageType.MS)
        self.assertEqual(parsed.patterns, {0: 425, 1: -9585, 2: -2023})
        self.assertEqual(parsed.data, "010202")
        self.assertEqual(parsed.clock_pattern, 0)
        self.assertEqual(parsed.sync_pattern, 1)
        self.assertEqual(parsed.rssi, 0xE4)
        self.assertTrue(parsed.overflow)

    def test_preserves_negative_sync_marker(self) -> None:
        parsed = parse_ms_message("MS;P0=400;D=01;CP=0;SP=-1;")

        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.sync_pattern, -1)

    def test_models_mu_and_mc_without_ms_only_validation(self) -> None:
        self.assertEqual(
            parse_signalduino_message("MU;P0=400;D=01;CP=0;").message_type,
            MessageType.MU,
        )
        self.assertEqual(
            parse_signalduino_message("MC;LL=-400;LH=400;D=01;C=1234;L=20;").message_type,
            MessageType.MC,
        )
        self.assertIsNone(parse_ms_message("MU;P0=400;D=01;CP=0;"))

    def test_rejects_unknown_type_and_invalid_indices(self) -> None:
        self.assertIsNone(parse_signalduino_message("not-a-message"))
        self.assertIsNone(parse_signalduino_message("MS;P0=400;CP=broken;"))

    def test_all_legacy_decoders_reject_non_ms_and_malformed_indices(self) -> None:
        decoders = (
            decode_itv1_ms,
            decode_doorbell_ms,
            decode_doorbell41_ms,
            decode_freetec32_1_ms,
            decode_weather0_4_ms,
            decode_weather0_1_ms,
        )
        valid_body = "P0=400;P1=-10000;D=0101;CP=0;SP=1;"

        for decoder in decoders:
            with self.subTest(decoder=decoder.__name__, message_type="MU"):
                self.assertEqual(decoder(f"MU;{valid_body}"), [])
            with self.subTest(decoder=decoder.__name__, invalid="CP"):
                self.assertEqual(decoder("MS;P0=400;P1=-10000;D=01;CP=bad;"), [])


if __name__ == "__main__":
    unittest.main()
