"""Regression tests for Fine Offset WH25/WH25A/WH32B FSK captures."""

import json
from pathlib import Path
import unittest

from ha_signalduino.protocol_engine import decode_protocol_frames
from ha_signalduino.protocols import PROTOCOL_REGISTRY
from ha_signalduino.weather_wh25 import decode_weather_wh25_payload


def _bits(payload: bytes) -> str:
    return "".join(f"{byte:08b}" for byte in payload)


def _payload(
    *,
    sensor_id: int = 0x23,
    temperature: float = 24.7,
    humidity: int = 65,
    pressure: float = 1000.0,
    battery_ok: bool = True,
    bitsum: bool = False,
) -> bytes:
    temperature_raw = round(temperature * 10) + 400
    pressure_raw = round(pressure * 10)
    encoded = (
        f"E{sensor_id:02X}"
        f"{(0x8 if battery_ok else 0) | (temperature_raw >> 8):X}"
        f"{temperature_raw & 0xFF:02X}"
        f"{humidity:02X}{pressure_raw:04X}"
    )
    data = bytearray.fromhex(encoded)
    data.append(sum(data) & 0xFF)
    if bitsum:
        xor = 0
        for byte in data[:6]:
            xor ^= byte
        data.append(((xor & 0x0F) << 4) | (xor >> 4))
    return bytes(data)


def _mn_message(payload: bytes) -> str:
    return f"MN;D={payload.hex().upper()};R=61;"


class WeatherWh25Tests(unittest.TestCase):
    def test_preserved_protocol_205_capture_fixtures(self) -> None:
        fixture_path = (
            Path(__file__).parent
            / "fixtures"
            / "protocol_205_messages.json"
        )
        fixtures = json.loads(fixture_path.read_text(encoding="utf-8"))

        self.assertEqual(fixtures["version"], 1)
        for fixture in fixtures["messages"]:
            with self.subTest(name=fixture["name"]):
                frames = decode_protocol_frames(
                    PROTOCOL_REGISTRY["205"],
                    fixture["serialized"],
                )
                if fixture["variant"] == "invalid":
                    self.assertEqual(frames, [])
                    continue

                self.assertEqual(len(frames), 1)
                self.assertEqual(
                    frames[0].bits,
                    _bits(bytes.fromhex(fixture["payload"])),
                )
                reading = decode_weather_wh25_payload(frames[0].bits)
                self.assertIsNotNone(reading)
                assert reading is not None
                self.assertEqual(
                    reading.bitsum_validated,
                    fixture["bitsum_validated"],
                )

    def test_decodes_live_sd_ws_205_captures(self) -> None:
        captures = (
            ("ECC25E38258DF6", 20.6, 56, 961.3),
            ("ECC2665F258C24", 21.4, 95, 961.2),
            ("ECC2665F258D25", 21.4, 95, 961.3),
        )

        for encoded, temperature, humidity, pressure in captures:
            with self.subTest(encoded=encoded):
                reading = decode_weather_wh25_payload(_bits(bytes.fromhex(encoded)))

                self.assertIsNotNone(reading)
                assert reading is not None
                self.assertEqual(reading.sensor_id, 0xCC)
                self.assertEqual(reading.temperature, temperature)
                self.assertEqual(reading.humidity, humidity)
                self.assertEqual(reading.pressure, pressure)
                self.assertFalse(reading.battery_ok)
                self.assertFalse(reading.bitsum_validated)

    def test_decodes_reference_shape_without_bitsum(self) -> None:
        reading = decode_weather_wh25_payload(_bits(_payload()))

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.sensor_id, 0x23)
        self.assertEqual(reading.temperature, 24.7)
        self.assertEqual(reading.humidity, 65)
        self.assertEqual(reading.pressure, 1000.0)
        self.assertTrue(reading.battery_ok)
        self.assertFalse(reading.bitsum_validated)

    def test_decodes_2051_reversed_nibble_bitsum(self) -> None:
        reading = decode_weather_wh25_payload(_bits(_payload(bitsum=True)))

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertTrue(reading.bitsum_validated)
        self.assertEqual(reading.temperature, 24.7)

    def test_rejects_bad_checksum_bad_bitsum_and_bad_family(self) -> None:
        payload = bytearray(_payload(bitsum=True))
        bad_checksum = bytearray(payload)
        bad_checksum[6] ^= 1
        bad_bitsum = bytearray(payload)
        bad_bitsum[7] ^= 1
        bad_family = bytearray(payload)
        bad_family[0] = 0x24
        bad_family[6] = sum(bad_family[:6]) & 0xFF
        xor = 0
        for byte in bad_family[:6]:
            xor ^= byte
        bad_family[7] = ((xor & 0x0F) << 4) | (xor >> 4)

        self.assertIsNone(decode_weather_wh25_payload(_bits(bad_checksum)))
        self.assertIsNone(decode_weather_wh25_payload(_bits(bad_bitsum)))
        self.assertIsNone(decode_weather_wh25_payload(_bits(bad_family)))

    def test_rejects_invalid_lengths_and_message_types(self) -> None:
        self.assertIsNone(decode_weather_wh25_payload("0" * 55))
        self.assertIsNone(decode_weather_wh25_payload("0" * 72))
        frames = decode_protocol_frames(
            PROTOCOL_REGISTRY["205"],
            "MS;P0=58;D=0;CP=0;SP=-1;",
        )
        self.assertEqual(frames, [])

    def test_capture_prefers_valid_bitsum_and_ignores_fifo_padding(self) -> None:
        payload = _payload(bitsum=True)
        frames = decode_protocol_frames(
            PROTOCOL_REGISTRY["205"],
            _mn_message(payload + b"\x00" * 12),
        )

        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].bits, _bits(payload))
        reading = decode_weather_wh25_payload(frames[0].bits)
        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertTrue(reading.bitsum_validated)

    def test_capture_accepts_unvalidated_bitsum_padding_as_protocol_205(self) -> None:
        payload = _payload()
        frames = decode_protocol_frames(
            PROTOCOL_REGISTRY["205"],
            _mn_message(payload + b"\x00" * 13),
        )

        self.assertEqual(len(frames), 1)
        self.assertEqual(len(frames[0].bits), 56)

    def test_capture_rejects_nonzero_invalid_bitsum_byte(self) -> None:
        payload = bytearray(_payload(bitsum=True))
        payload[7] ^= 1
        frames = decode_protocol_frames(
            PROTOCOL_REGISTRY["205"],
            _mn_message(bytes(payload) + b"\x00" * 12),
        )
        self.assertEqual(frames, [])

    def test_invalid_measurements_are_unavailable(self) -> None:
        reading = decode_weather_wh25_payload(
            _bits(_payload(humidity=101, pressure=700.0))
        )

        self.assertIsNotNone(reading)
        assert reading is not None
        self.assertEqual(reading.temperature, 24.7)
        self.assertIsNone(reading.humidity)
        self.assertIsNone(reading.pressure)

    def test_identity_stays_stable_for_measurement_changes(self) -> None:
        original = decode_protocol_frames(
            PROTOCOL_REGISTRY["205"], _mn_message(_payload())
        )
        changed = decode_protocol_frames(
            PROTOCOL_REGISTRY["205"],
            _mn_message(
                _payload(
                    temperature=19.3,
                    humidity=72,
                    pressure=987.6,
                    battery_ok=False,
                )
            ),
        )

        self.assertEqual(original[0].address, changed[0].address)
        self.assertEqual(original[0].address, "P205#23")
        self.assertNotEqual(original[0].bits, changed[0].bits)

    def test_changed_sensor_id_creates_different_identity(self) -> None:
        changed = decode_protocol_frames(
            PROTOCOL_REGISTRY["205"], _mn_message(_payload(sensor_id=0x24))
        )
        self.assertEqual(changed[0].address, "P205#24")

    def test_does_not_decode_as_wh31_or_wh65(self) -> None:
        message = _mn_message(_payload())

        self.assertEqual(decode_protocol_frames(PROTOCOL_REGISTRY["125"], message), [])
        self.assertEqual(decode_protocol_frames(PROTOCOL_REGISTRY["204"], message), [])
        self.assertEqual(len(decode_protocol_frames(PROTOCOL_REGISTRY["205"], message)), 1)

    def test_registry_contract(self) -> None:
        spec = PROTOCOL_REGISTRY["205"]

        self.assertEqual(spec.name, "Fine Offset WH25 / WH25A / WH32B FSK weather sensor")
        self.assertEqual(spec.known_freqs_hz, (868_300_000, 868_350_000))
        self.assertEqual(spec.development_status, "stable")
        self.assertTrue(spec.enabled_by_default)
        self.assertEqual((spec.length_min, spec.length_max), (56, 64))


if __name__ == "__main__":
    unittest.main()
