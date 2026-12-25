"""Payload and frame regressions for RFFHEM weather protocol 0.1."""

import unittest

from ha_signalduino.weather0_1 import decode_weather0_1_ms, decode_weather0_1_payload


class Weather0_1Tests(unittest.TestCase):
    def test_decodes_live_capture(self) -> None:
        message = (
            "MS;P0=425;P1=-9588;P2=-4578;P3=-2022;"
            "D=0102030302020303020203020203030303030302020202030203020203"
            "0102030302020303020203020203030303030302020202030203020203"
            "0102030302020303020203020203030303030302020202030203020203"
            "0102030302020303020203020203030303030302020202030203020203"
            "01020303;CP=0;SP=1;O;"
        )

        frames = decode_weather0_1_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "weather0.1")
        self.assertEqual(frames[0].bits, "1001100110110000001111010110")
        self.assertEqual(frames[0].address, "P0.1#10011001")

    def test_decodes_live_payload(self) -> None:
        reading = decode_weather0_1_payload("1001100110110000001111010110")

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.sensor_id, 0x99)
        self.assertEqual(reading.channel, 4)
        self.assertEqual(reading.temperature, 6.1)
        self.assertIsNone(reading.humidity)
        self.assertTrue(reading.battery_ok)
        self.assertFalse(reading.manual_mode)

    def test_decodes_humidity_payload(self) -> None:
        bits = f"{0x5A:08b}1011{(-52 & 0xFFF):012b}{57:08b}"

        reading = decode_weather0_1_payload(bits)

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.sensor_id, 0x5A)
        self.assertEqual(reading.channel, 4)
        self.assertEqual(reading.temperature, -5.2)
        self.assertEqual(reading.humidity, 57)
        self.assertTrue(reading.battery_ok)


if __name__ == "__main__":
    unittest.main()
