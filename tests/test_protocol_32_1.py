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

    def test_decodes_rffhem_32_live_door_capture_claimed_by_itv1(self) -> None:
        message = (
            "MS;P0=171;P1=-6071;P2=-592;P3=569;P4=-220;P5=214;"
            "D=0102023434023434340202023434023434340234020202343401520"
            "234340234343402020234340234343402340202023434010202343402"
            "343434020202343402343434023402020234340102023434023434340"
            "20202343402343434023402020234340152;CP=0;SP=1;O;"
        )

        frames = decode_protocol_ms("32.1", message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].address, "P32#371BA3")

    def test_decodes_second_live_freetec_capture(self) -> None:
        message = (
            "MS;P0=158;P1=-6324;P2=575;P3=-249;P4=-650;P5=200;P6=150;"
            "D=0123042323042323042304232304042323230423040404232301230"
            "423230423230423042323040423232304230404042323012304232304"
            "232354230423230464232323642364040423230123042323042323042"
            "30423230404232323042304040423230123;CP=0;SP=1;O;"
        )

        frames = decode_protocol_ms("32.1", message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].address, "P32#B6B3A3")


if __name__ == "__main__":
    unittest.main()
