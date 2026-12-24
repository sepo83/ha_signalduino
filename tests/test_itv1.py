"""Tests for the pure ITv1 timing decoder."""

import unittest

from itv1 import (
    FrameConfirmer,
    IntertechnoFrame,
    _decode_itv1_ms_legacy,
    _decode_freetec32_1_ms_legacy,
    _decode_doorbell41_ms_legacy,
    decode_doorbell_ms,
    decode_doorbell41_ms,
    decode_itv1,
    decode_itv1_ms,
    decode_freetec32_1_ms,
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

    def test_decodes_complete_frames_from_captured_overflowed_doorbell_burst(self) -> None:
        captures = [
            "MS;P0=195;P1=-6019;P2=-593;P3=595;P4=-192;"
            "D=01020234340234343402020234340234343402340202023434010202343402343434020202343402343434023402020234340102023434023434340202023434023434340234020202343401020234340234343402020234340234343402340202023434010202343402343434020202343402343434023402020234340102;CP=0;SP=1;O;",
            "MS;P0=203;P1=-6013;P2=-590;P3=172;P4=591;P5=-184;"
            "D=01023245450245454502020245450245454502450202024545010202454502454545020202454502454545024502020245450102024545024545450202024545024545450245020202454501020245450245454502020245450245454502450202024545010202454502454545020202454502454545024502020245450102;CP=0;SP=1;O;",
        ]

        for message in captures:
            with self.subTest(message=message[:24]):
                frames = decode_itv1_ms(message)

                self.assertEqual(len(frames), 5)
                self.assertTrue(all(frame.encoding == "ev1527" for frame in frames))
                self.assertTrue(all(frame.address == "00110111000110111010" for frame in frames))
                self.assertTrue(all(frame.command == "0011" for frame in frames))

                legacy_frames = _decode_itv1_ms_legacy(message)
                self.assertEqual(frames, legacy_frames)

    def test_engine_matches_legacy_for_synthetic_repeated_frames(self) -> None:
        first_bits = "0" * 16 + "00000001"
        second_bits = "1" * 24
        message = timings_to_ms(encode_bits(first_bits) + encode_bits(second_bits))

        self.assertIsNotNone(message)
        self.assertEqual(decode_itv1_ms(message), _decode_itv1_ms_legacy(message))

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

    def test_captured_doorbell_ms_is_generic_ring_frame(self) -> None:
        message = (
            "MS;P0=-4078;P1=626;P2=-1029;P3=917;P4=402;P5=-300;"
            "P6=-1786;P7=-2508;P8=-10000;"
            "D=01232323245454242424646474242454545454545454546323232324545424242464647424245454545454545454632323232454542424246464742424545454545454545463232323245454242424646474242454545454545454548;"
            "CP=4;SP=8;"
        )

        frames = decode_doorbell_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell")
        self.assertTrue(frames[0].address.startswith("doorbell_400_"))
        self.assertEqual(frames[0].command, message.split("D=", 1)[1].split(";", 1)[0])

    def test_second_captured_doorbell_ms_is_generic_ring_frame(self) -> None:
        message = (
            "MS;P0=412;P1=-9568;P2=-1996;P3=-4558;"
            "D=01020202030302020303020303020202020202030302030203020303020102020203030202030302030302020202020203030203020302030302010202020303020203030203030202020202020303020302030203030201020202030302020303020303020202020202030302030203020303020102020203030202030302;"
            "CP=0;SP=1;O;"
        )

        frames = decode_doorbell_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell")

    def test_real_klingel_ms_without_sync_is_generic_ring_frame(self) -> None:
        message = (
            "MS;P0=-7624;P1=1743;P2=-595;P3=2542;P4=-2164;P5=965;P6=10000;"
            "D=012341232541012341232541012341232541012341232541012341232541"
            "012341232541012341232541012341232541012341232541012341232541"
            "012341232541012341232541012341232541012341232541012341232541"
            "012341232541012341232541012341232541012341232541012341232541"
            "012341232541012341232541012341232541012341232541012341232541"
            "01234123254101234123254101234123254101234123254101234126;"
            "CP=1;SP=-1;"
        )

        frames = decode_doorbell_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell")
        self.assertEqual(decode_freetec32_1_ms(message), [])
        self.assertEqual(
            frames[0].address,
            "doorbell_1700_0_012341232541",
        )

    def test_raw_burst_without_sync_is_forwarded_as_generic_frame(self) -> None:
        timings = [650, -1050, 925, -1025] * 2
        for _ in range(12):
            timings.extend((425, -300, 175, -550))

        message = timings_to_ms(timings)

        self.assertIsNotNone(message)
        self.assertIn(";SP=-1;", message)
        frames = decode_doorbell_ms(message)
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell")

    def test_decodes_rffhem_freetec_32_1_reference_frame(self) -> None:
        message = (
            "MS;P0=-266;P1=160;P3=-690;P4=580;P5=-6628;"
            "D=15131313401340134013401313404040404040404040404040;"
            "CP=1;SP=5;O;"
        )

        frames = decode_freetec32_1_ms(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].encoding, "doorbell32.1")
        self.assertEqual(frames[0].bits, "000101010100111111111111")
        self.assertEqual(frames[0].address, "P32#154FFF")
        self.assertEqual(frames, _decode_freetec32_1_ms_legacy(message))

    def test_decodes_protocol_41_and_matches_legacy(self) -> None:
        bits = "0" * 16 + "1" * 16
        data = "01" + "".join("02" if bit == "0" else "34" for bit in bits)
        message = (
            "MS;P0=500;P1=-7000;P2=-1500;P3=1500;P4=-500;"
            f"D={data};CP=0;SP=1;"
        )

        frames = decode_doorbell41_ms(message)

        self.assertEqual(frames, _decode_doorbell41_ms_legacy(message))
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].bits, bits)
        self.assertEqual(frames[0].address, f"P41#{bits[:16]}")
        self.assertEqual(frames[0].command, bits[16:])

    def test_protocol_41_rejects_overflow_and_wrong_length(self) -> None:
        bits = "0" * 32
        data = "01" + "".join("02" if bit == "0" else "34" for bit in bits)
        valid = (
            "MS;P0=500;P1=-7000;P2=-1500;P3=1500;P4=-500;"
            f"D={data};CP=0;SP=1;"
        )

        self.assertEqual(decode_doorbell41_ms(valid + "O;"), [])
        self.assertEqual(
            decode_doorbell41_ms(valid.replace("D=01" + "02" * 32, "D=01" + "02" * 31)),
            [],
        )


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