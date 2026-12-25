"""Regression tests for RFFHEM protocol 41."""

import unittest

from tests.helpers import decode_protocol_ms


class Protocol41Tests(unittest.TestCase):
    @staticmethod
    def _valid_message() -> str:
        bits = "0" * 16 + "1" * 16
        data = "01" + "".join("02" if bit == "0" else "34" for bit in bits)
        return (
            "MS;P0=500;P1=-7000;P2=-1500;P3=1500;P4=-500;"
            f"D={data};CP=0;SP=1;"
        )

    def test_decodes_protocol_41(self) -> None:
        bits = "0" * 16 + "1" * 16

        frames = decode_protocol_ms("41", self._valid_message())

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].bits, bits)
        self.assertEqual(frames[0].address, f"P41#{bits[:16]}")
        self.assertEqual(frames[0].command, bits[16:])

    def test_rejects_overflow_and_wrong_length(self) -> None:
        valid = self._valid_message()
        short_bits = "0" * 31
        short_message = (
            "MS;P0=500;P1=-7000;P2=-1500;P3=1500;P4=-500;"
            "D=01" + "02" * len(short_bits) + ";CP=0;SP=1;"
        )

        self.assertEqual(decode_protocol_ms("41", valid + "O;"), [])
        self.assertEqual(decode_protocol_ms("41", short_message), [])


if __name__ == "__main__":
    unittest.main()
