"""Regression tests for the RFFHEM FreeTec 32.1 protocol."""

import unittest

from tests.helpers import decode_protocol_ms


class Protocol32_1Tests(unittest.TestCase):
    def test_decodes_rffhem_reference_frame(self) -> None:
        message = (
            "MS;P0=-266;P1=160;P3=-690;P4=580;P5=-6628;"
            "D=15131313401340134013401313404040404040404040404040;"
            "CP=1;SP=5;O;"
        )

        frames = decode_protocol_ms("32.1", message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell32.1")
        self.assertEqual(frames[0].bits, "000101010100111111111111")
        self.assertEqual(frames[0].address, "P32#154FFF")

    def test_unknown_generic_capture_is_not_claimed(self) -> None:
        message = (
            "MS;P0=-7624;P1=1743;P2=-595;P3=2542;P4=-2164;P5=965;P6=10000;"
            "D=012341232541012341232541012341232541012341232541012341232541;"
            "CP=1;SP=-1;"
        )

        self.assertEqual(decode_protocol_ms("32.1", message), [])


if __name__ == "__main__":
    unittest.main()
