"""Regression tests for overflowed generic doorbell frames."""

import unittest

from ha_signalduino.protocol_fallback import decode_doorbell_ms


class OverflowDoorbellTests(unittest.TestCase):
    def test_overflowed_captured_doorbell_is_generic_ring_frame(self) -> None:
        message = (
            "MS;P0=440;P1=-9572;P2=-2010;P3=-4563;"
            "D=01020202020302020303020303020202020202030202030203020303020102020202030202030302030302020202020203020203020302030302010202020203020203030203030202020202020302020302030203030201020202020302020303020303020202020202030202030203020303020102020202030202030302;"
            "CP=0;SP=1;O;"
        )

        frames = decode_doorbell_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell")
        self.assertTrue(frames[0].address.startswith("doorbell_400_10000_"))


if __name__ == "__main__":
    unittest.main()
