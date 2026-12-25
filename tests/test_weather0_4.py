"""Regression tests for RFFHEM protocol 0.4 weather frames."""

import unittest

from ha_signalduino.weather0_1 import decode_weather0_1_ms, decode_weather0_1_payload
from ha_signalduino.weather0_4 import decode_weather0_4_ms, decode_weather0_4_payload


class Weather0_4Tests(unittest.TestCase):
    @staticmethod
    def _message(bit_count: int, bits: str | None = None) -> str:
        if bits is None:
            bits = "0" * bit_count
        data = "01" + "".join("02" if bit == "0" else "03" for bit in bits)
        return (
            "MS;P0=450;P1=-9450;P2=-1800;P3=-4050;"
            f"D={data};CP=0;SP=1;"
        )

    def test_live_attachment_is_not_0_4_frame_length(self) -> None:
        message = (
            "MS;P0=425;P1=-9585;P2=-2023;P3=-4578;"
            "D=01020303020302020303020303020202020202030203020303020303020102030302030202030302030302020202020203020302030302030302010203030203020203030203030202020202020302030203030203030201020303020302020303020303020202020202030203020303020303020102030302030202030302;"
            "CP=0;SP=1;O;"
        )

        self.assertEqual(decode_weather0_4_ms(message), [])

    def test_decodes_synthetic_36_bit_0_4_frame(self) -> None:
        message = self._message(36, "0" * 18 + "1" * 18)

        frames = decode_weather0_4_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "weather0.4")
        self.assertTrue(frames[0].bits.startswith("0" * 18))

    def test_decodes_rffhem_reference_frame(self) -> None:
        message = (
            "MS;P0=443;P3=-9169;P4=-1993;P5=-3954;"
            "D=030405040505050505050404040404040404040505050504050405050504040405;"
            "CP=0;SP=3;R=14;O;m0;"
        )

        frames = decode_weather0_4_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(len(frames[0].bits), 32)
        self.assertEqual(frames[0].encoding, "weather0.4")

    def test_accepts_all_rffhem_frame_lengths(self) -> None:
        for bit_count in range(32, 37):
            with self.subTest(bit_count=bit_count):
                frames = decode_weather0_4_ms(self._message(bit_count))
                self.assertEqual(len(frames), 1)
                self.assertEqual(len(frames[0].bits), bit_count)

    def test_decodes_rffhem_reference_payload(self) -> None:
        bits = "01011111100000000011110101110001"

        reading = decode_weather0_4_payload(bits)

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.sensor_id, 0x5F)
        self.assertEqual(reading.temperature, 6.1)
        self.assertTrue(reading.battery_ok)
        self.assertFalse(reading.manual_mode)
        self.assertEqual(reading.trend, "falling")

    def test_decodes_negative_auriol_temperature(self) -> None:
        # 5F sensor, normal battery/manual bits, 11-bit -5.2 C, steady trend.
        bits = f"{0x5F:08b}{0x8:04b}{(-52 & 0xFFF):012b}{0:08b}"

        reading = decode_weather0_4_payload(bits)

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.temperature, -5.2)

    def test_rejects_non_auriol_payload_lengths(self) -> None:
        self.assertIsNone(decode_weather0_4_payload("0" * 31))
        self.assertIsNone(decode_weather0_4_payload("0" * 37))
        self.assertIsNone(decode_weather0_4_payload("x" * 32))

    def test_rejects_frames_outside_rffhem_length_range(self) -> None:
        self.assertEqual(decode_weather0_4_ms(self._message(31)), [])
        self.assertEqual(decode_weather0_4_ms(self._message(37)), [])

    def test_rejects_unknown_data_pattern(self) -> None:
        message = self._message(36).replace("D=01", "D=04", 1)

        self.assertEqual(decode_weather0_4_ms(message), [])

    def test_deduplicates_repeated_codes_in_one_burst(self) -> None:
        frame = self._message(36).split("D=", 1)[1].split(";", 1)[0]
        message = (
            "MS;P0=450;P1=-9450;P2=-1800;P3=-4050;"
            f"D={frame}{frame};CP=0;SP=1;"
        )

        frames = decode_weather0_4_ms(message)

        self.assertEqual(len(frames), 1)

    def test_decodes_protocol_0_1_live_capture(self) -> None:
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

    def test_protocol_0_1_accepts_rffhem_lengths(self) -> None:
        for bit_count in range(24, 33):
            bits = "01" * (bit_count // 2) + ("0" if bit_count % 2 else "")
            data = "01" + "".join("03" if bit == "0" else "02" for bit in bits)
            message = (
                "MS;P0=400;P1=-10000;P2=-4800;P3=-2400;"
                f"D={data};CP=0;SP=1;"
            )
            with self.subTest(bit_count=bit_count):
                frames = decode_weather0_1_ms(message)
                self.assertEqual(len(frames), 1)
                self.assertEqual(frames[0].bits, bits)

    def test_protocol_0_1_rejects_unknown_bit_pattern(self) -> None:
        message = (
            "MS;P0=400;P1=-10000;P2=-4800;P3=-2400;P4=-900;"
            "D=01" + "04" * 24 + ";CP=0;SP=1;"
        )
        self.assertEqual(decode_weather0_1_ms(message), [])

    def test_decodes_protocol_0_1_live_payload(self) -> None:
        reading = decode_weather0_1_payload("1001100110110000001111010110")

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.sensor_id, 0x99)
        self.assertEqual(reading.channel, 4)
        self.assertEqual(reading.temperature, 6.1)
        self.assertIsNone(reading.humidity)
        self.assertTrue(reading.battery_ok)
        self.assertFalse(reading.manual_mode)

    def test_decodes_protocol_0_1_humidity_payload(self) -> None:
        bits = f"{0x5A:08b}1011{(-52 & 0xFFF):012b}{57:08b}"
        reading = decode_weather0_1_payload(bits)

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.sensor_id, 0x5A)
        self.assertEqual(reading.channel, 4)
        self.assertEqual(reading.temperature, -5.2)
        self.assertEqual(reading.humidity, 57)
        self.assertTrue(reading.battery_ok)

    def test_protocol_0_4_address_is_stable_across_temperature_changes(self) -> None:
        first_bits = f"{0x5F:08b}{0x8:04b}{61:012b}{0:08b}"
        second_bits = f"{0x5F:08b}{0x8:04b}{72:012b}{0:08b}"

        first = decode_weather0_4_ms(self._message(32, first_bits))[0]
        second = decode_weather0_4_ms(self._message(32, second_bits))[0]

        self.assertEqual(first.device_key, second.device_key)
        self.assertEqual(first.address, "P0.4#01011111")
        self.assertNotEqual(first.bits, second.bits)
