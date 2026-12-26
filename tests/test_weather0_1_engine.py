"""Regression tests for the declarative protocol 0.1 migration."""

import unittest

from ha_signalduino.protocol_engine import demodulate_protocol
from ha_signalduino.protocols import PROTOCOL_REGISTRY
from ha_signalduino.weather0_1 import decode_weather0_1_ms


LIVE_CAPTURE = (
    "MS;P0=425;P1=-9588;P2=-4578;P3=-2022;"
    "D=0102030302020303020203020203030303030302020202030203020203"
    "0102030302020303020203020203030303030302020202030203020203"
    "0102030302020303020203020203030303030302020202030203020203"
    "0102030302020303020203020203030303030302020202030203020203"
    "01020303;CP=0;SP=1;O;"
)


def message_for(bits: str) -> str:
    data = "01" + "".join("03" if bit == "0" else "02" for bit in bits)
    return (
        "MS;P0=400;P1=-10000;P2=-4800;P3=-2400;"
        f"D={data};CP=0;SP=1;"
    )


def mebus_bits(sensor_id: int, raw_temperature: int, status: int) -> str:
    nibbles = [
        sensor_id >> 4,
        sensor_id & 0xF,
        (raw_temperature >> 8) & 0xF,
        (raw_temperature >> 4) & 0xF,
        raw_temperature & 0xF,
        status & 0xF,
    ]
    crc = (sum(nibbles) - 1) & 0xF
    return "".join(f"{nibble:04b}" for nibble in [crc, *nibbles])


class Weather0_1EngineTests(unittest.TestCase):
    def test_live_capture_decodes_expected_frame(self) -> None:
        frames = decode_weather0_1_ms(LIVE_CAPTURE)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].bits, "1001100110110000001111010110")
        self.assertEqual(frames[0].address, "P0.1#Mebus:9B")

    def test_all_rffhem_lengths_demodulate_expected_bits(self) -> None:
        spec = PROTOCOL_REGISTRY["0.1"]
        for bit_count in range(24, 33):
            with self.subTest(bit_count=bit_count):
                bits = "01" * (bit_count // 2) + ("0" if bit_count % 2 else "")
                frames = demodulate_protocol(spec, message_for(bits))
                self.assertEqual([frame.bits for frame in frames], [bits])

    def test_unknown_pattern_is_rejected_by_engine_and_compatibility_api(self) -> None:
        message = (
            "MS;P0=400;P1=-10000;P2=-4800;P3=-2400;P4=-900;"
            "D=01" + "04" * 24 + ";CP=0;SP=1;"
        )

        self.assertEqual(decode_weather0_1_ms(message), [])

    def test_device_address_is_stable_across_measurements(self) -> None:
        first = decode_weather0_1_ms(message_for(mebus_bits(0x9B, 0x020, 0x6)))[0]
        second = decode_weather0_1_ms(message_for(mebus_bits(0x9B, 0x030, 0x1)))[0]

        self.assertEqual(first.device_key, second.device_key)
        self.assertEqual(first.address, "P0.1#Mebus:9B")
        self.assertNotEqual(first.bits, second.bits)

    def test_device_address_uses_model_and_sensor_id(self) -> None:
        frames = [
            decode_weather0_1_ms(message_for(mebus_bits(sensor_id, 0x020, 0x6)))[0]
            for sensor_id in (0x19, 0x39, 0x89, 0xA9)
        ]

        self.assertEqual(
            {frame.device_key for frame in frames},
            {
                "weather0.1_P0.1#Mebus:19",
                "weather0.1_P0.1#Mebus:39",
                "weather0.1_P0.1#Mebus:89",
                "weather0.1_P0.1#Mebus:A9",
            },
        )

    def test_registry_has_rffhem_timing_and_separate_hooks(self) -> None:
        spec = PROTOCOL_REGISTRY["0.1"]

        self.assertIsNone(spec.clockabs)
        self.assertEqual(spec.sync, (1, -26))
        self.assertIsNotNone(spec.device_identity)
        self.assertIsNotNone(spec.payload_decoder)
        self.assertIsNot(spec.device_identity, spec.payload_decoder)


if __name__ == "__main__":
    unittest.main()
