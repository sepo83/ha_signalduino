"""Payload and frame regressions for RFFHEM weather protocol 0.1."""

import unittest

from ha_signalduino.weather0_1 import (
    decode_weather0_1_ms,
    decode_weather0_1_payload,
    decode_weather0_1_tcm97_payload,
)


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
        self.assertEqual(frames[0].address, "P0.1#Mebus:9B")

    def test_decodes_live_payload(self) -> None:
        reading = decode_weather0_1_payload("1001100110110000001111010110")

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.model, "Mebus")
        self.assertEqual(reading.sensor_id, 0x9B)
        self.assertEqual(reading.channel, 1)
        self.assertEqual(reading.temperature, 6.1)
        self.assertIsNone(reading.humidity)
        self.assertTrue(reading.battery_ok)
        self.assertFalse(reading.manual_mode)

    def test_decodes_auriol_fallback_without_humidity(self) -> None:
        bits = f"{int('5ABFCC01', 16):032b}"

        reading = decode_weather0_1_payload(bits)

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.model, "AURIOL")
        self.assertEqual(reading.sensor_id, 0x5A)
        self.assertEqual(reading.channel, 0)
        self.assertEqual(reading.temperature, -5.2)
        self.assertIsNone(reading.humidity)
        self.assertTrue(reading.battery_ok)
        self.assertFalse(reading.manual_mode)
        self.assertEqual(reading.trend, "falling")

    def test_decodes_abs700_24_bit_payload(self) -> None:
        reading = decode_weather0_1_payload(f"{int('8F2102', 16):024b}")

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.model, "ABS700")
        self.assertEqual(reading.sensor_id, 0x8F)
        self.assertEqual(reading.temperature, 33.2)
        self.assertIsNone(reading.channel)
        self.assertTrue(reading.battery_ok)
        self.assertFalse(reading.manual_mode)

    def test_decodes_explicit_tcm97_payload(self) -> None:
        reading = decode_weather0_1_tcm97_payload(f"{int('5A00D0', 16):024b}")

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.model, "TCM97...")
        self.assertEqual(reading.sensor_id, 0x5A)
        self.assertEqual(reading.temperature, 5.2)
        self.assertIsNone(reading.channel)

    def test_decodes_current_live_capture_with_shifted_prefix(self) -> None:
        message = (
            "MS;P0=382;P1=-9609;P2=-2055;P3=-4610;"
            "D=01020203030302020303020303020202020203020302030203020303020102020303030202030302030302020202020302030203020302030302010202030303020203030203030202020202030203020302030203030201020203030302020303020303020202020203020302030203020303020102020303030202030302;"
            "CP=0;SP=1;O;"
        )

        frames = decode_weather0_1_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].bits, "0011100110110000010101010110")
        self.assertEqual(frames[0].address, "P0.1#Mebus:9B")
        reading = decode_weather0_1_payload(frames[0].bits)
        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.model, "Mebus")
        self.assertEqual(reading.sensor_id, 0x9B)
        self.assertEqual(reading.temperature, 8.5)
        self.assertIsNone(reading.humidity)


if __name__ == "__main__":
    unittest.main()
