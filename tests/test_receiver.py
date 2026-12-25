"""Tests for gateway routing and the protocol-neutral reception pipeline."""

import unittest

from errors import UnsupportedMessageTypeError
from receiver import (
    decode_frame_payload,
    frame_has_payload_decoder,
    receive_signalduino_event,
    reception_is_duplicate,
)
from message import parse_signalduino_event_strict


class ReceiverTests(unittest.TestCase):
    def test_routes_and_decodes_itv1_event(self) -> None:
        message = (
            "MS;P0=300;P1=-9300;P2=900;P3=-300;"
            "D=01" + "23" * 24 + ";CP=0;SP=1;"
        )
        result = receive_signalduino_event(
            {
                "source_id": "rf-gateway-433",
                "message_type": "MS",
                "gateway_frequency_hz": 433_920_000,
                "message": message,
            },
            "rf-gateway-433",
        )

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result.message.raw, message)
        self.assertEqual(len(result.frames), 1)
        self.assertEqual(result.frames[0].protocol_id, "3")
        self.assertEqual(result.frames[0].encoding, "pt2262")

    def test_ignores_events_for_another_gateway_before_parsing(self) -> None:
        self.assertIsNone(
            receive_signalduino_event(
                {"source_id": "rf-gateway-868", "message": "invalid"},
                "rf-gateway-433",
            )
        )

    def test_rejects_valid_but_unsupported_event_types(self) -> None:
        with self.assertRaises(UnsupportedMessageTypeError):
            receive_signalduino_event(
                {
                    "source_id": "rf-gateway-433",
                    "message_type": "MU",
                    "message": "MU;P0=400;D=01;CP=0;",
                },
                "rf-gateway-433",
            )

    def test_payload_dispatch_uses_registered_hook(self) -> None:
        message = (
            "MS;P0=450;P1=-9450;P2=-1800;P3=-4050;"
            "D=01" + "03" * 12 + "02" * 20 + ";CP=0;SP=1;"
        )
        result = receive_signalduino_event(
            {"source_id": "gateway", "message_type": "MS", "message": message},
            "gateway",
        )

        self.assertIsNotNone(result)
        assert result is not None
        frame = result.frames[0]
        self.assertEqual(frame.protocol_id, "0.4")
        self.assertTrue(frame_has_payload_decoder(frame))
        self.assertIsNotNone(decode_frame_payload(frame))

    def test_deduplicates_equal_structure_within_window(self) -> None:
        recent = {}
        first = {
            "source_id": "gateway",
            "message_type": "MS",
            "message": "MS;P0=300;D=01;CP=0;SP=-1;R=10;",
        }
        second = {**first, "message": first["message"].replace("R=10", "R=20")}

        first_result = receive_signalduino_event(first, "gateway", recent, 10.0)
        second_result = receive_signalduino_event(second, "gateway", recent, 10.2)

        assert first_result is not None and second_result is not None
        self.assertFalse(first_result.duplicate)
        self.assertTrue(second_result.duplicate)

    def test_duplicate_tracking_expires(self) -> None:
        recent = {}
        data = {
            "source_id": "gateway",
            "message_type": "MS",
            "message": "MS;P0=300;D=01;CP=0;SP=-1;",
        }

        receive_signalduino_event(data, "gateway", recent, 10.0)
        result = receive_signalduino_event(data, "gateway", recent, 10.4)

        assert result is not None
        self.assertFalse(result.duplicate)

    def test_duplicate_tracking_is_gateway_and_type_scoped(self) -> None:
        recent = {}
        first = parse_signalduino_event_strict(
            {"source_id": "gateway-a", "message": "MS;P0=300;D=01;CP=0;"}
        )
        other_gateway = parse_signalduino_event_strict(
            {"source_id": "gateway-b", "message": "MS;P0=300;D=01;CP=0;"}
        )
        other_type = parse_signalduino_event_strict(
            {"source_id": "gateway-a", "message": "MU;P0=300;D=01;CP=0;"}
        )

        self.assertFalse(reception_is_duplicate(first, recent, 10.0))
        self.assertFalse(reception_is_duplicate(other_gateway, recent, 10.1))
        self.assertFalse(reception_is_duplicate(other_type, recent, 10.2))


if __name__ == "__main__":
    unittest.main()
