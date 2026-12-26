"""Tests for protocol-neutral SIGNALduino message parsing."""

import json
from pathlib import Path
import unittest

from ha_signalduino.protocol_fallback import decode_doorbell_ms
from ha_signalduino.weather0_1 import decode_weather0_1_ms
from ha_signalduino.weather0_4 import decode_weather0_4_ms
from .helpers import decode_protocol_ms


def decode_itv1_ms(message: str):
    return decode_protocol_ms("3", message)


def decode_doorbell41_ms(message: str):
    return decode_protocol_ms("41", message)


def decode_freetec32_1_ms(message: str):
    return decode_protocol_ms("32.1", message)


from ha_signalduino.message import (
    parse_ms_message,
    parse_signalduino_event,
    parse_signalduino_event_strict,
    parse_signalduino_message,
    parse_signalduino_message_strict,
)
from ha_signalduino.models import MessageType
from ha_signalduino.errors import GatewayMetadataError, MessageParseError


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

    def test_attaches_consistent_gateway_event_metadata(self) -> None:
        parsed = parse_signalduino_event(
            {
                "source_id": "rf-gateway-433",
                "gateway_frequency_hz": 433_920_000,
                "message_type": "MS",
                "message": "MS;P0=400;D=01;CP=0;SP=-1;",
            }
        )

        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.source_id, "rf-gateway-433")
        self.assertEqual(parsed.gateway_frequency_hz, 433_920_000)
        self.assertIs(parsed.message_type, MessageType.MS)

    def test_rejects_inconsistent_gateway_event_metadata(self) -> None:
        base = {
            "source_id": "rf-gateway-433",
            "gateway_frequency_hz": 433_920_000,
            "message_type": "MS",
            "message": "MS;P0=400;D=01;CP=0;SP=-1;",
        }

        self.assertIsNone(
            parse_signalduino_event({**base, "message_type": "MU"})
        )
        self.assertIsNone(
            parse_signalduino_event({**base, "gateway_frequency_hz": "invalid"})
        )

    def test_strict_parsers_expose_typed_error_codes(self) -> None:
        with self.assertRaises(MessageParseError) as message_error:
            parse_signalduino_message_strict("not-a-message")
        self.assertEqual(message_error.exception.code, "invalid_message")

        with self.assertRaises(GatewayMetadataError) as metadata_error:
            parse_signalduino_event_strict(
                {
                    "message": "MS;P0=400;D=01;CP=0;SP=-1;",
                    "source_id": "",
                }
            )
        self.assertEqual(metadata_error.exception.code, "invalid_gateway_metadata")

    def test_rejects_unknown_type_and_invalid_indices(self) -> None:
        self.assertIsNone(parse_signalduino_message("not-a-message"))
        self.assertIsNone(parse_signalduino_message("MS;P0=400;CP=broken;"))

    def test_all_protocol_decoders_reject_non_ms_and_malformed_indices(self) -> None:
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

    def test_shared_esphome_message_fixtures(self) -> None:
        fixture_path = Path(__file__).parent / "fixtures" / "signalduino_messages.json"
        fixtures = json.loads(fixture_path.read_text(encoding="utf-8"))

        self.assertEqual(fixtures["version"], 1)
        for fixture in fixtures["messages"]:
            with self.subTest(name=fixture["name"]):
                parsed = parse_signalduino_message(fixture["serialized"])
                self.assertIsNotNone(parsed)
                assert parsed is not None
                expected = fixture["expected"]
                self.assertEqual(parsed.message_type.value, expected["message_type"])
                self.assertEqual(
                    parsed.patterns,
                    {int(index, 16): duration for index, duration in expected["patterns"].items()},
                )
                self.assertEqual(parsed.data, expected["data"])
                self.assertEqual(parsed.clock_pattern, expected["clock_pattern"])
                self.assertEqual(parsed.sync_pattern, expected["sync_pattern"])
                self.assertEqual(parsed.overflow, expected["overflow"])
                self.assertEqual(parsed.rssi, expected["rssi"])

    def test_esphome_sync_contract_covers_single_and_late_occurrences(self) -> None:
        source = (
            Path(__file__).parents[1]
            / "esphome"
            / "components"
            / "signalduino_ms"
            / "signalduino_ms.cpp"
        ).read_text(encoding="utf-8")

        self.assertNotIn("count <= 1", source)
        self.assertNotIn("std::min<size_t>(120", source)
        self.assertIn("sequence_index + 1 < capture.sequence_count", source)

        for pulse_count in (40, 160):
            with self.subTest(pulse_count=pulse_count):
                data = "0" * (pulse_count - 1) + "1"
                parsed = parse_ms_message(
                    f"MS;P0=300;P1=-9300;D={data};CP=0;SP=1;"
                )
                self.assertIsNotNone(parsed)
                assert parsed is not None
                self.assertEqual(parsed.sync_pattern, 1)
                self.assertEqual(parsed.data, data)

    def test_models_mn_fifo_packet_with_rssi(self) -> None:
        parsed = parse_signalduino_message(
            "MN;D=245067E287410000000100020000008C14;R=71;"
        )

        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertIs(parsed.message_type, MessageType.MN)
        self.assertEqual(parsed.data, "245067E287410000000100020000008C14")
        self.assertEqual(parsed.rssi, 71)
        self.assertIsNone(parse_ms_message("MN;D=245067;R=71;"))


if __name__ == "__main__":
    unittest.main()
