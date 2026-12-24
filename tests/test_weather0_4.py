"""Regression tests for RFFHEM protocol 0.4 weather frames."""

import unittest

from itv1 import decode_weather0_4_ms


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


if __name__ == "__main__":
    unittest.main()
