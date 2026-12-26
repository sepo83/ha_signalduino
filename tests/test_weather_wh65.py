"""Regression tests for Fine Offset WH65 868 MHz FSK captures."""

import unittest

from ha_signalduino.protocols import PROTOCOL_REGISTRY
from ha_signalduino.weather_wh65 import (
    decode_weather_wh65_mn,
    decode_weather_wh65_payload,
)


REFERENCE_PAYLOAD = bytes.fromhex("245067E287410000000100020000008C14")


def bits_from_bytes(payload: bytes) -> str:
    return "".join(f"{byte:08b}" for byte in payload)


def _run_message(bits: str, invert: bool = False) -> str:
    if invert:
        bits = bits.translate(str.maketrans("01", "10"))
    runs: list[tuple[str, int]] = []
    for bit in bits:
        if runs and runs[-1][0] == bit:
            sign, count = runs[-1]
            runs[-1] = (sign, count + 1)
        else:
            runs.append((bit, 1))

    durations = {value: None for value in ()}
    sequence: list[int] = []
    patterns: list[str] = []
    for bit, count in runs:
        duration = count * 58 * (1 if bit == "1" else -1)
        if duration not in durations:
            durations[duration] = len(durations)
            patterns.append(f"P{len(patterns):X}={duration}")
        sequence.append(durations[duration])

    return (
        "MS;"
        + ";".join(patterns)
        + ";D="
        + "".join(f"{index:X}" for index in sequence)
        + ";CP=0;SP=-1;"
    )


def _mn_message(payload: bytes) -> str:
    return f"MN;D={payload.hex().upper()};R=71;"


class WeatherWh65Tests(unittest.TestCase):
    def test_decodes_reference_payload(self) -> None:
        reading = decode_weather_wh65_payload(bits_from_bytes(REFERENCE_PAYLOAD))

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.sensor_id, 0x50)
        self.assertEqual(reading.temperature, 24.7)
        self.assertEqual(reading.humidity, 65)
        self.assertEqual(reading.wind_direction, 359)
        self.assertAlmostEqual(reading.wind_speed, 0.0)
        self.assertEqual(reading.gust_speed, 0.0)
        self.assertAlmostEqual(reading.rainfall, 0.254)
        self.assertEqual(reading.uv_raw, 2)
        self.assertEqual(reading.uv_index, 0)
        self.assertEqual(reading.illuminance, 0.0)
        self.assertFalse(reading.battery_ok)

    def test_decodes_mn_capture_and_stable_identity(self) -> None:
        frames = decode_weather_wh65_mn(_mn_message(REFERENCE_PAYLOAD))

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].protocol_id, "204")
        self.assertEqual(frames[0].encoding, "weather204")
        self.assertEqual(frames[0].address, "P204#50")
        self.assertEqual(frames[0].bits, bits_from_bytes(REFERENCE_PAYLOAD))

    def test_accepts_original_16_byte_packet_without_sum_byte(self) -> None:
        frames = decode_weather_wh65_mn(_mn_message(REFERENCE_PAYLOAD[:16]))

        self.assertEqual(len(frames), 1)
        self.assertEqual(len(frames[0].bits), 128)

    def test_accepts_b20_fifo_padding_after_protocol_payload(self) -> None:
        frames = decode_weather_wh65_mn(_mn_message(REFERENCE_PAYLOAD + b"\x00\x00\x00"))

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].bits, bits_from_bytes(REFERENCE_PAYLOAD))

    def test_rejects_bad_crc_but_tolerates_optional_bad_sum(self) -> None:
        corrupt_crc = bytearray(REFERENCE_PAYLOAD)
        corrupt_crc[15] ^= 1
        corrupt_sum = bytearray(REFERENCE_PAYLOAD)
        corrupt_sum[16] ^= 1

        self.assertIsNone(decode_weather_wh65_payload(bits_from_bytes(bytes(corrupt_crc))))
        self.assertIsNotNone(decode_weather_wh65_payload(bits_from_bytes(bytes(corrupt_sum))))

    def test_rejects_wrong_family_length_and_message_type(self) -> None:
        wrong_family = bytearray(REFERENCE_PAYLOAD)
        wrong_family[0] = 0x25

        self.assertIsNone(decode_weather_wh65_payload(bits_from_bytes(bytes(wrong_family))))
        self.assertEqual(decode_weather_wh65_mn("MN;D=24;R=71;"), [])
        self.assertEqual(decode_weather_wh65_mn("MS;P0=58;P1=-58;D=01;CP=0;SP=-1;"), [])

    def test_registry_contract(self) -> None:
        spec = PROTOCOL_REGISTRY["204"]

        self.assertEqual(spec.name, "Fine Offset WH24 / WH65A/B FSK weather station")
        self.assertEqual(spec.known_freqs_hz, (868_350_000,))
        self.assertFalse(spec.enabled_by_default)
        self.assertIsNotNone(spec.capture_decoder)
        self.assertIsNotNone(spec.payload_decoder)
        self.assertEqual((spec.length_min, spec.length_max), (128, 136))


if __name__ == "__main__":
    unittest.main()
