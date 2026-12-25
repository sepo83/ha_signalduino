"""Tests for the declarative SIGNALduino demodulation engine."""

import unittest
from dataclasses import replace

from ha_signalduino.protocol_engine import demodulate_protocol, demodulate_registered, resolve_registered
from ha_signalduino.protocols import PROTOCOL_REGISTRY


class ProtocolEngineTests(unittest.TestCase):
    def test_demodulates_itv1_from_declarative_patterns(self) -> None:
        message = (
            "MS;P0=300;P1=-9300;P2=900;P3=-300;"
            "D=01" + "23" * 24 + ";CP=0;SP=1;"
        )

        frames = demodulate_protocol(PROTOCOL_REGISTRY["3"], message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].protocol_id, "3")
        self.assertEqual(frames[0].bits, "1" * 24)

    def test_demodulates_freetec_reference_frame(self) -> None:
        message = (
            "MS;P0=-266;P1=160;P3=-690;P4=580;P5=-6628;"
            "D=15131313401340134013401313404040404040404040404040;"
            "CP=1;SP=5;O;"
        )

        frames = demodulate_protocol(PROTOCOL_REGISTRY["32.1"], message)

        self.assertEqual([frame.bits for frame in frames], ["000101010100111111111111"])

    def test_rejects_clock_and_frame_length_mismatch(self) -> None:
        message = (
            "MS;P0=450;P1=-9450;P2=-1800;P3=-4050;"
            "D=01" + "02" * 31 + ";CP=0;SP=1;"
        )

        self.assertEqual(demodulate_protocol(PROTOCOL_REGISTRY["0.4"], message), [])
        self.assertEqual(
            demodulate_protocol(
                PROTOCOL_REGISTRY["3"], message.replace("P0=450", "P0=800")
            ),
            [],
        )

    def test_registered_engine_preserves_order_and_reports_ambiguity(self) -> None:
        message = (
            "MS;P0=300;P1=-9300;P2=900;P3=-300;"
            "D=01" + "23" * 24 + ";CP=0;SP=1;"
        )
        specs = (PROTOCOL_REGISTRY["0.4"], PROTOCOL_REGISTRY["3"])

        frames = demodulate_registered(message, specs)

        self.assertEqual([frame.protocol_id for frame in frames], ["3"])

    def test_resolution_uses_priority_and_exposes_ambiguity(self) -> None:
        message = (
            "MS;P0=300;P1=-9300;P2=900;P3=-300;"
            "D=01" + "23" * 24 + ";CP=0;SP=1;"
        )
        alternate = replace(
            PROTOCOL_REGISTRY["3"],
            id="test-alternate",
            decoder_priority=5,
        )

        result = resolve_registered(message, (PROTOCOL_REGISTRY["3"], alternate))

        self.assertTrue(result.ambiguous)
        self.assertEqual(result.protocol_ids, ("test-alternate", "3"))
        self.assertEqual([frame.protocol_id for frame in result.frames], ["test-alternate"])


if __name__ == "__main__":
    unittest.main()
