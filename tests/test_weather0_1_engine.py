"""Regression tests for the declarative protocol 0.1 migration."""

import unittest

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


class Weather0_1EngineTests(unittest.TestCase):
    def test_live_capture_decodes_expected_frame(self) -> None:
        frames = decode_weather0_1_ms(LIVE_CAPTURE)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].bits, "1001100110110000001111010110")
        self.assertEqual(frames[0].address, "P0.1#10011011")

    def test_all_rffhem_lengths_decode_expected_bits(self) -> None:
        for bit_count in range(24, 33):
            with self.subTest(bit_count=bit_count):
                bits = "01" * (bit_count // 2) + ("0" if bit_count % 2 else "")
                frames = decode_weather0_1_ms(message_for(bits))
                self.assertEqual([frame.bits for frame in frames], [bits])

    def test_unknown_pattern_is_rejected_by_engine_and_compatibility_api(self) -> None:
        message = (
            "MS;P0=400;P1=-10000;P2=-4800;P3=-2400;P4=-900;"
            "D=01" + "04" * 24 + ";CP=0;SP=1;"
        )

        self.assertEqual(decode_weather0_1_ms(message), [])

    def test_device_address_is_stable_across_measurements(self) -> None:
        sensor_id = "10011011"
        first = decode_weather0_1_ms(message_for("1000" + sensor_id + "00000010000000010110"))[0]
        second = decode_weather0_1_ms(message_for("0011" + sensor_id + "00000010000000100110"))[0]

        self.assertEqual(first.device_key, second.device_key)
        self.assertEqual(first.address, "P0.1#10011011")
        self.assertNotEqual(first.bits, second.bits)

    def test_device_address_is_stable_across_live_bit_prefixes(self) -> None:
        prefix_variants = ("0001", "0011", "1000", "1010")
        common = "100110110000010101010110"

        frames = [
            decode_weather0_1_ms(message_for(prefix + common))[0]
            for prefix in prefix_variants
        ]

        self.assertEqual(
            {frame.device_key for frame in frames},
            {"weather0.1_P0.1#10011011"},
        )
        self.assertEqual(
            {frame.bits[4:12] for frame in frames},
            {"10011011"},
        )

    def test_registry_has_separate_payload_and_identity_hooks(self) -> None:
        spec = PROTOCOL_REGISTRY["0.1"]

        self.assertIsNotNone(spec.device_identity)
        self.assertIsNotNone(spec.payload_decoder)
        self.assertIsNot(spec.device_identity, spec.payload_decoder)


if __name__ == "__main__":
    unittest.main()
