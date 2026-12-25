"""Regression tests for the declarative protocol 0.1 migration."""

import unittest

from itv1 import decode_weather0_1_ms as decode_weather0_1_ms_legacy
from protocols import PROTOCOL_REGISTRY
from weather0_1 import decode_weather0_1_ms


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
    def test_live_capture_matches_legacy_decoder(self) -> None:
        frames = decode_weather0_1_ms(LIVE_CAPTURE)

        self.assertEqual(frames, decode_weather0_1_ms_legacy(LIVE_CAPTURE))
        self.assertEqual(frames[0].bits, "1001100110110000001111010110")
        self.assertEqual(frames[0].address, "P0.1#10011001")

    def test_all_rffhem_lengths_match_legacy_decoder(self) -> None:
        for bit_count in range(24, 33):
            with self.subTest(bit_count=bit_count):
                bits = "01" * (bit_count // 2) + ("0" if bit_count % 2 else "")
                message = message_for(bits)
                self.assertEqual(
                    decode_weather0_1_ms(message),
                    decode_weather0_1_ms_legacy(message),
                )

    def test_unknown_pattern_is_rejected_by_both_paths(self) -> None:
        message = (
            "MS;P0=400;P1=-10000;P2=-4800;P3=-2400;P4=-900;"
            "D=01" + "04" * 24 + ";CP=0;SP=1;"
        )

        self.assertEqual(decode_weather0_1_ms(message), [])
        self.assertEqual(decode_weather0_1_ms(message), decode_weather0_1_ms_legacy(message))

    def test_device_address_is_stable_across_measurements(self) -> None:
        prefix = "10011001"
        first = decode_weather0_1_ms(message_for(prefix + "0010000000000001"))[0]
        second = decode_weather0_1_ms(message_for(prefix + "0010000000000010"))[0]

        self.assertEqual(first.device_key, second.device_key)
        self.assertEqual(first.address, "P0.1#10011001")
        self.assertNotEqual(first.bits, second.bits)

    def test_registry_has_separate_payload_and_identity_hooks(self) -> None:
        spec = PROTOCOL_REGISTRY["0.1"]

        self.assertIsNotNone(spec.device_identity)
        self.assertIsNotNone(spec.payload_decoder)
        self.assertIsNot(spec.device_identity, spec.payload_decoder)


if __name__ == "__main__":
    unittest.main()
