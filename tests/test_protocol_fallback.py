"""Regression tests for the optional protocol-0 fallback."""

import unittest

from ha_signalduino.protocol_fallback import decode_doorbell_ms
from tests.helpers import timings_to_ms


class Protocol0FallbackTests(unittest.TestCase):
    def test_captured_doorbell_ms_is_generic_ring_frame(self) -> None:
        message = (
            "MS;P0=-4078;P1=626;P2=-1029;P3=917;P4=402;P5=-300;"
            "P6=-1786;P7=-2508;P8=-10000;"
            "D=01232323245454242424646474242454545454545454546323232324545424242464647424245454545454545454632323232454542424246464742424545454545454545463232323245454242424646474242454545454545454548;"
            "CP=4;SP=8;"
        )

        frames = decode_doorbell_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell")
        self.assertTrue(frames[0].address.startswith("doorbell_400_"))
        self.assertEqual(frames[0].command, message.split("D=", 1)[1].split(";", 1)[0])

    def test_second_captured_doorbell_ms_is_generic_ring_frame(self) -> None:
        message = (
            "MS;P0=412;P1=-9568;P2=-1996;P3=-4558;"
            "D=01020202030302020303020303020202020202030302030203020303020102020203030202030302030302020202020203030203020302030302010202020303020203030203030202020202020303020302030203030201020202030302020303020303020202020202030302030203020303020102020203030202030302;"
            "CP=0;SP=1;O;"
        )

        frames = decode_doorbell_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell")

    def test_real_klingel_ms_without_sync_is_generic_ring_frame(self) -> None:
        message = (
            "MS;P0=-7624;P1=1743;P2=-595;P3=2542;P4=-2164;P5=965;P6=10000;"
            "D=012341232541012341232541012341232541012341232541012341232541"
            "012341232541012341232541012341232541012341232541012341232541"
            "012341232541012341232541012341232541012341232541012341232541"
            "012341232541012341232541012341232541012341232541012341232541"
            "012341232541012341232541012341232541012341232541012341232541"
            "012341232541012341232541012341232541012341232541012341232541"
            "01234123254101234123254101234123254101234123254101234126;"
            "CP=1;SP=-1;"
        )

        frames = decode_doorbell_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell")
        self.assertEqual(frames[0].address, "doorbell_1700_0_012341232541")

    def test_raw_burst_without_sync_is_forwarded_as_generic_frame(self) -> None:
        timings = [650, -1050, 925, -1025] * 2
        for _ in range(12):
            timings.extend((425, -300, 175, -550))

        message = timings_to_ms(timings)

        self.assertIsNotNone(message)
        self.assertIn(";SP=-1;", message)
        frames = decode_doorbell_ms(message)
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell")


if __name__ == "__main__":
    unittest.main()
