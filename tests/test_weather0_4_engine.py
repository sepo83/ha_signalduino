"""Regression tests for the declarative protocol 0.4 migration."""

import unittest

from itv1 import decode_weather0_4_ms as decode_weather0_4_ms_legacy
from protocols import PROTOCOL_REGISTRY
from weather0_4 import decode_weather0_4_ms


RFFHEM_REFERENCE = (
    "MS;P0=443;P3=-9169;P4=-1993;P5=-3954;"
    "D=030405040505050505050404040404040404040505050504050405050504040405;"
    "CP=0;SP=3;R=14;O;m0;"
)


def message_for(bits: str) -> str:
    data = "01" + "".join("02" if bit == "0" else "03" for bit in bits)
    return (
        "MS;P0=450;P1=-9450;P2=-1800;P3=-4050;"
        f"D={data};CP=0;SP=1;"
    )


class Weather0_4EngineTests(unittest.TestCase):
    def test_rffhem_reference_matches_legacy_decoder(self) -> None:
        frames = decode_weather0_4_ms(RFFHEM_REFERENCE)

        self.assertEqual(frames, decode_weather0_4_ms_legacy(RFFHEM_REFERENCE))
        self.assertEqual(len(frames), 1)
        self.assertEqual(len(frames[0].bits), 32)
        self.assertEqual(frames[0].address, "P0.4#01011111")

    def test_all_rffhem_lengths_match_legacy_decoder(self) -> None:
        for bit_count in range(32, 37):
            with self.subTest(bit_count=bit_count):
                bits = "01" * (bit_count // 2) + ("0" if bit_count % 2 else "")
                message = message_for(bits)
                self.assertEqual(
                    decode_weather0_4_ms(message),
                    decode_weather0_4_ms_legacy(message),
                )

    def test_outside_lengths_and_unknown_patterns_are_rejected(self) -> None:
        for bit_count in (31, 37):
            with self.subTest(bit_count=bit_count):
                message = message_for("0" * bit_count)
                self.assertEqual(decode_weather0_4_ms(message), [])
                self.assertEqual(
                    decode_weather0_4_ms(message),
                    decode_weather0_4_ms_legacy(message),
                )

        unknown = message_for("0" * 32).replace("D=01", "D=04", 1)
        self.assertEqual(decode_weather0_4_ms(unknown), [])
        self.assertEqual(
            decode_weather0_4_ms(unknown),
            decode_weather0_4_ms_legacy(unknown),
        )

    def test_repeated_code_is_deduplicated(self) -> None:
        frame = "01" + "02" * 32
        message = (
            "MS;P0=450;P1=-9450;P2=-1800;P3=-4050;"
            f"D={frame}{frame};CP=0;SP=1;"
        )

        self.assertEqual(decode_weather0_4_ms(message), decode_weather0_4_ms_legacy(message))
        self.assertEqual(len(decode_weather0_4_ms(message)), 1)

    def test_device_address_is_stable_across_measurements(self) -> None:
        prefix = "01011111"
        first = decode_weather0_4_ms(message_for(prefix + "100000000000000000000000"))[0]
        second = decode_weather0_4_ms(message_for(prefix + "100000000000000000000001"))[0]

        self.assertEqual(first.device_key, second.device_key)
        self.assertEqual(first.address, "P0.4#01011111")
        self.assertNotEqual(first.bits, second.bits)

    def test_registry_has_separate_payload_and_identity_hooks(self) -> None:
        spec = PROTOCOL_REGISTRY["0.4"]

        self.assertIsNotNone(spec.device_identity)
        self.assertIsNotNone(spec.payload_decoder)
        self.assertIsNot(spec.device_identity, spec.payload_decoder)


if __name__ == "__main__":
    unittest.main()
