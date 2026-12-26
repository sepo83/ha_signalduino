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


def _crc8(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x31) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def _with_crc(payload: bytes) -> bytes:
    updated = bytearray(payload)
    updated[15] = _crc8(updated[:15])
    return bytes(updated)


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

    def test_rejects_malformed_and_out_of_range_fifo_lengths(self) -> None:
        self.assertEqual(decode_weather_wh65_mn("MN;D=GG;R=71;"), [])
        self.assertEqual(decode_weather_wh65_mn("MN;D=245;R=71;"), [])
        self.assertEqual(decode_weather_wh65_mn(_mn_message(REFERENCE_PAYLOAD[:15])), [])
        self.assertEqual(decode_weather_wh65_mn(_mn_message(REFERENCE_PAYLOAD + b"\x00" * 4)), [])

    def test_accepts_protocol_payload_with_nonzero_fifo_padding(self) -> None:
        for padding_length in (1, 2, 3):
            with self.subTest(padding_length=padding_length):
                frames = decode_weather_wh65_mn(
                    _mn_message(REFERENCE_PAYLOAD + b"\xA5" * padding_length)
                )
                self.assertEqual(len(frames), 1)
                self.assertEqual(frames[0].bits, bits_from_bytes(REFERENCE_PAYLOAD))

    def test_sentinel_values_are_unavailable_not_zero(self) -> None:
        payload = bytearray(REFERENCE_PAYLOAD)
        payload[2] = 0xFF
        payload[3] = (payload[3] & 0x03) | 0x97
        payload[4] = 0xFF
        payload[5] = 0xFF
        payload[6] = 0xFF
        payload[7] = 0xFF
        payload[10:15] = b"\xFF" * 5
        reading = decode_weather_wh65_payload(bits_from_bytes(_with_crc(bytes(payload))))

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertIsNone(reading.temperature)
        self.assertIsNone(reading.humidity)
        self.assertIsNone(reading.wind_direction)
        self.assertIsNone(reading.wind_speed)
        self.assertIsNone(reading.gust_speed)
        self.assertIsNone(reading.uv_raw)
        self.assertIsNone(reading.uv_index)
        self.assertIsNone(reading.illuminance)

    def test_identity_stability_depends_only_on_sensor_id(self) -> None:
        changed_readings = bytearray(REFERENCE_PAYLOAD)
        changed_readings[4] = 0x00
        changed_readings[5] = 70
        changed_readings[8] = 0x00
        changed_readings[9] = 0x0A
        changed = decode_weather_wh65_mn(_mn_message(_with_crc(bytes(changed_readings))))
        original = decode_weather_wh65_mn(_mn_message(REFERENCE_PAYLOAD))
        self.assertEqual(changed[0].address, original[0].address)
        self.assertNotEqual(changed[0].bits, original[0].bits)

        changed_id = bytearray(changed_readings)
        changed_id[1] = 0x51
        moved = decode_weather_wh65_mn(_mn_message(_with_crc(bytes(changed_id))))
        self.assertEqual(moved[0].address, "P204#51")
        self.assertNotEqual(moved[0].address, changed[0].address)

    def test_physically_invalid_values_are_unavailable(self) -> None:
        payload = bytearray(REFERENCE_PAYLOAD)
        payload[2] = 0x68
        payload[3] = (payload[3] & 0x7F) | 0x80
        payload[5] = 101
        reading = decode_weather_wh65_payload(bits_from_bytes(_with_crc(bytes(payload))))

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertIsNone(reading.humidity)
        self.assertIsNone(reading.wind_direction)

    def test_decodes_live_20_byte_capture(self) -> None:
        message = "MN;D=247A3381B16300003B490002000000FCE8204954;"
        frames = decode_weather_wh65_mn(message)

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].protocol_id, "204")
        self.assertEqual(frames[0].address, "P204#7A")
        self.assertEqual(len(frames[0].bits), 136)
        reading = decode_weather_wh65_payload(frames[0].bits)
        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.temperature, 3.3)
        self.assertEqual(reading.humidity, 99)
        self.assertEqual(reading.wind_direction, 307)
        self.assertEqual(reading.wind_speed, 0.0)
        self.assertEqual(reading.gust_speed, 0.0)
        self.assertEqual(reading.rainfall, 3854.958)
        self.assertEqual(reading.uv_index, 0)
        self.assertEqual(reading.illuminance, 0.0)
        self.assertFalse(reading.battery_ok)

    def test_registry_contract(self) -> None:
        spec = PROTOCOL_REGISTRY["204"]

        self.assertEqual(spec.name, "Fine Offset WH24 / WH65A/B FSK weather station")
        self.assertEqual(spec.known_freqs_hz, (868_350_000,))
        self.assertEqual(spec.development_status, "stable")
        self.assertTrue(spec.enabled_by_default)
        self.assertIsNotNone(spec.capture_decoder)
        self.assertIsNotNone(spec.payload_decoder)
        self.assertEqual((spec.length_min, spec.length_max), (128, 136))


if __name__ == "__main__":
    unittest.main()
