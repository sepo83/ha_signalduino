"""Tests for the pure ITv1 timing decoder."""

import unittest

from itv1 import (
    FrameConfirmer,
    IntertechnoFrame,
    decode_itv1,
    decode_itv1_ms,
    timings_to_ms,
)


def encode_bits(bits: str, clock: int = 300) -> list[int]:
    timings = [clock, -(31 * clock)]
    for bit in bits:
        timings.extend((3 * clock, -clock) if bit == "1" else (clock, -(3 * clock)))
    return timings


class DecodeITV1Tests(unittest.TestCase):
    def test_decodes_pt2262_address_and_command(self) -> None:
        bits = "0" * 16 + "00000001"
        message = timings_to_ms(encode_bits(bits))

        self.assertIsNotNone(message)
        self.assertTrue(message.startswith("MS;P0=300;P1=-9300;"))
        self.assertIn("D=", message)
        self.assertIn(";CP=0;SP=1;", message)
        frames = decode_itv1_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "pt2262")
        self.assertEqual(frames[0].address, "0" * 8)
        self.assertEqual(frames[0].command, "000F")

    def test_decodes_ev1527_address_and_command(self) -> None:
        bits = "10101010101010101010" + "1100"

        frames = decode_itv1(encode_bits(bits))

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "ev1527")
        self.assertEqual(frames[0].address, bits[:20])
        self.assertEqual(frames[0].command, bits[20:])

    def test_decodes_repeated_frames(self) -> None:
        first_bits = "0" * 16 + "00000001"
        second_bits = "1" * 24

        frames = decode_itv1(encode_bits(first_bits) + encode_bits(second_bits))

        self.assertEqual([frame.bits for frame in frames], [first_bits, second_bits])

    def test_decodes_from_signalduino_ms_message(self) -> None:
        bits = "0" * 16 + "00000001"
        message = timings_to_ms(encode_bits(bits))

        self.assertIsNotNone(message)
        self.assertEqual(decode_itv1_ms(message)[0].bits, bits)

    def test_rejects_overflowed_ms_message(self) -> None:
        message = (
            "MS;P0=300;P1=-9300;P2=900;P3=-300;P4=-900;"
            "D=01" + "24" * 12 + ";CP=0;SP=1;O;"
        )

        self.assertEqual(decode_itv1_ms(message), [])

    def test_rejects_incomplete_or_unmatched_frame(self) -> None:
        self.assertEqual(decode_itv1([300, -9300, 900, -300]), [])
        self.assertEqual(decode_itv1([0, -20, 0, -40]), [])

    def test_rejects_idle_baseline_from_unpressed_doorbell(self) -> None:
        timings = [
            419,
            -9565,
            449,
            -2011,
            426,
            -1999,
            451,
            -4569,
            426,
            -4590,
            425,
            -4558,
            451,
            -2003,
            425,
            -2017,
            426,
            -4570,
            451,
            -4548,
            450,
            -2015,
            425,
            -4571,
        ]

        self.assertEqual(decode_itv1(timings), [])


class FrameConfirmerTests(unittest.TestCase):
    def test_requires_two_identical_frames_within_window(self) -> None:
        frame = IntertechnoFrame("0" * 16 + "00000001", "pt2262", "0" * 8, "000F")
        confirmer = FrameConfirmer(required_frames=2, window_seconds=2.0)

        self.assertFalse(confirmer.observe(frame, now=10.0))
        self.assertTrue(confirmer.observe(frame, now=10.2))

    def test_frame_after_window_starts_new_confirmation(self) -> None:
        frame = IntertechnoFrame("0" * 16 + "00000001", "pt2262", "0" * 8, "000F")
        confirmer = FrameConfirmer(required_frames=2, window_seconds=2.0)

        self.assertFalse(confirmer.observe(frame, now=10.0))
        self.assertFalse(confirmer.observe(frame, now=12.1))


if __name__ == "__main__":
    unittest.main()