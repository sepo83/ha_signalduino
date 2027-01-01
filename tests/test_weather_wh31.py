"""Regression tests for Fine Offset WH31/DP50 868 MHz FSK captures."""

import unittest

from ha_signalduino.protocol_engine import decode_protocol_frames
from ha_signalduino.protocols import PROTOCOL_REGISTRY
from ha_signalduino.weather_wh31 import (
    decode_weather_wh31_mn,
    decode_weather_wh31_payload,
)


REFERENCE_CAPTURES = (
    ("3024817F1CF565", 1, False, -1.7, 28),
    ("3024F2394535F9", 8, False, 16.9, 69),
    ("30248A272C78A9", 1, True, 15.1, 44),
)


def bits_from_bytes(payload: bytes) -> str:
    return "".join(f"{byte:08b}" for byte in payload)


def crc8(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x31) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def with_integrity(payload: bytes) -> bytes:
    updated = bytearray(payload[:7])
    updated[5] = crc8(updated[:5])
    updated[6] = sum(updated[:6]) & 0xFF
    return bytes(updated)


def mn_message(payload: bytes) -> str:
    return f"MN;D={payload.hex().upper()};R=71;"


class WeatherWh31Tests(unittest.TestCase):
    def test_decodes_all_original_reference_captures(self) -> None:
        for encoded, channel, low_battery, temperature, humidity in REFERENCE_CAPTURES:
            with self.subTest(encoded=encoded):
                reading = decode_weather_wh31_payload(bits_from_bytes(bytes.fromhex(encoded)))

                self.assertIsNotNone(reading)
                assert reading is not None
                self.assertEqual(reading.sensor_id, 0x24)
                self.assertEqual(reading.channel, channel)
                self.assertEqual(reading.battery_ok, not low_battery)
                self.assertEqual(reading.temperature, temperature)
                self.assertEqual(reading.humidity, humidity)

    def test_decodes_mn_capture_and_stable_identity(self) -> None:
        frames = decode_weather_wh31_mn(mn_message(bytes.fromhex(REFERENCE_CAPTURES[0][0])))

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].protocol_id, "125")
        self.assertEqual(frames[0].encoding, "weather125")
        self.assertEqual(frames[0].address, "P125#24:CH1")
        self.assertEqual(len(frames[0].bits), 56)

    def test_accepts_supported_family_codes(self) -> None:
        for family in (0x30, 0x37):
            with self.subTest(family=family):
                payload = bytearray.fromhex(REFERENCE_CAPTURES[0][0])
                payload[0] = family
                reading = decode_weather_wh31_payload(bits_from_bytes(with_integrity(payload)))
                self.assertIsNotNone(reading)

    def test_rejects_wrong_family_crc_checksum_and_length(self) -> None:
        payload = bytearray.fromhex(REFERENCE_CAPTURES[0][0])
        wrong_family = bytearray(payload)
        wrong_family[0] = 0x24
        bad_crc = bytearray(payload)
        bad_crc[5] ^= 1
        bad_sum = bytearray(payload)
        bad_sum[6] ^= 1

        self.assertIsNone(decode_weather_wh31_payload(bits_from_bytes(with_integrity(wrong_family))))
        self.assertIsNone(decode_weather_wh31_payload(bits_from_bytes(bad_crc)))
        self.assertIsNone(decode_weather_wh31_payload(bits_from_bytes(bad_sum)))
        self.assertIsNone(decode_weather_wh31_payload("0" * 55))
        self.assertIsNone(decode_weather_wh31_payload("0" * 57))

    def test_rejects_malformed_and_wrong_message_types(self) -> None:
        self.assertEqual(decode_weather_wh31_mn("MN;D=30GG817F1CF565;"), [])
        self.assertEqual(decode_weather_wh31_mn("MN;D=30;"), [])
        self.assertEqual(decode_weather_wh31_mn("MS;P0=58;D=0;CP=0;SP=-1;"), [])

    def test_accepts_observed_fifo_padding_and_ignores_it(self) -> None:
        payload = bytes.fromhex(REFERENCE_CAPTURES[0][0])
        for padding in (b"\x00", b"\xA5" * 13):
            with self.subTest(length=len(payload + padding)):
                frames = decode_weather_wh31_mn(mn_message(payload + padding))
                self.assertEqual(len(frames), 1)
                self.assertEqual(frames[0].bits, bits_from_bytes(payload))

    def test_rejects_more_than_fifo_packet_capacity(self) -> None:
        payload = bytes.fromhex(REFERENCE_CAPTURES[0][0]) + b"\x00" * 14
        self.assertEqual(decode_weather_wh31_mn(mn_message(payload)), [])

    def test_invalid_humidity_is_unavailable(self) -> None:
        payload = bytearray.fromhex(REFERENCE_CAPTURES[0][0])
        payload[4] = 0xFF
        reading = decode_weather_wh31_payload(bits_from_bytes(with_integrity(payload)))

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.temperature, -1.7)
        self.assertIsNone(reading.humidity)

    def test_identity_is_stable_when_measurements_change(self) -> None:
        payload = bytearray.fromhex(REFERENCE_CAPTURES[0][0])
        payload[4] = 70
        changed = decode_weather_wh31_mn(mn_message(with_integrity(payload)))
        original = decode_weather_wh31_mn(
            mn_message(bytes.fromhex(REFERENCE_CAPTURES[0][0]))
        )

        self.assertEqual(changed[0].address, original[0].address)
        self.assertNotEqual(changed[0].bits, original[0].bits)

        payload[1] = 0x25
        moved = decode_weather_wh31_mn(mn_message(with_integrity(payload)))
        self.assertEqual(moved[0].address, "P125#25:CH1")
        self.assertNotEqual(moved[0].address, original[0].address)

    def test_different_channel_creates_different_identity(self) -> None:
        payload = bytearray.fromhex(REFERENCE_CAPTURES[0][0])
        bits = list(bits_from_bytes(payload))
        bits[17:20] = "110"
        channel_two_payload = bytearray(
            int("".join(bits[index:index + 8]), 2) for index in range(0, 56, 8)
        )
        changed = decode_weather_wh31_mn(mn_message(with_integrity(channel_two_payload)))
        original = decode_weather_wh31_mn(
            mn_message(bytes.fromhex(REFERENCE_CAPTURES[0][0]))
        )

        self.assertEqual(changed[0].address, "P125#24:CH7")
        self.assertNotEqual(changed[0].address, original[0].address)

    def test_wh31_does_not_decode_as_protocol_204(self) -> None:
        payload = bytes.fromhex(REFERENCE_CAPTURES[0][0])
        message = mn_message(payload)

        self.assertEqual(
            decode_protocol_frames(PROTOCOL_REGISTRY["204"], message),
            [],
        )
        self.assertEqual(len(decode_protocol_frames(PROTOCOL_REGISTRY["125"], message)), 1)

    def test_registry_contract(self) -> None:
        spec = PROTOCOL_REGISTRY["125"]

        self.assertEqual(spec.name, "Fine Offset WH31 / DP50 FSK weather sensor")
        self.assertEqual(spec.known_freqs_hz, (868_350_000,))
        self.assertEqual(spec.encodings, ("weather125",))
        self.assertEqual(spec.development_status, "experimental")
        self.assertFalse(spec.enabled_by_default)
        self.assertIsNotNone(spec.capture_decoder)
        self.assertIsNotNone(spec.payload_decoder)
        self.assertEqual((spec.length_min, spec.length_max), (56, 56))


if __name__ == "__main__":
    unittest.main()
