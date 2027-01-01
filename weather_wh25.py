"""Fine Offset WH25/WH25A/WH32B 868 MHz FSK payload decoder."""

# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from dataclasses import dataclass

from .models import DecodedFrame, MessageType, SignalDuinoMessage
from .protocol_model import PayloadMetadata


@dataclass(frozen=True)
class WeatherWh25Reading:
    """Values decoded from a WH25-family seven- or eight-byte frame."""

    sensor_id: int
    temperature: float | None
    humidity: int | None
    pressure: float | None
    battery_ok: bool
    bitsum_validated: bool


class WeatherWh25PayloadError(ValueError):
    """WH25 payload length or integrity validation failed."""


def _payload_bytes(bits: str) -> bytes:
    if len(bits) not in (56, 64) or any(bit not in "01" for bit in bits):
        raise WeatherWh25PayloadError(
            "Protocol 205 payload must contain seven or eight bytes"
        )

    payload = bytes(
        int(bits[index:index + 8], 2) for index in range(0, len(bits), 8)
    )
    encoded = payload.hex().upper()
    if encoded[0] != "E":
        raise WeatherWh25PayloadError("Protocol 205 family nibble is not E")
    if (sum(payload[:6]) & 0xFF) != payload[6]:
        raise WeatherWh25PayloadError("Protocol 205 checksum mismatch")
    if len(payload) == 8:
        bitsum = 0
        for byte in payload[:6]:
            bitsum ^= byte
        expected = (bitsum & 0x0F) << 4 | bitsum >> 4
        if payload[7] != expected:
            raise WeatherWh25PayloadError("Protocol 205.1 bitsum mismatch")
    return payload


def decode_weather_wh25_payload(bits: str) -> WeatherWh25Reading | None:
    """Decode a checksum-validated Fine Offset WH25-family frame."""
    try:
        payload = _payload_bytes(bits)
    except WeatherWh25PayloadError:
        return None

    encoded = payload.hex().upper()
    bit_string = "".join(f"{byte:08b}" for byte in payload)
    sensor_id = int(encoded[1:3], 16)
    temperature_raw = (int(encoded[3], 16) & 0x03) * 256 + int(encoded[4:6], 16)
    temperature = (temperature_raw - 400) / 10
    pressure_raw = int(encoded[8:12], 16)
    humidity = int(encoded[6:8], 16)
    pressure = pressure_raw / 10

    return WeatherWh25Reading(
        sensor_id=sensor_id,
        temperature=temperature if -40 <= temperature <= 80 else None,
        humidity=humidity if humidity <= 100 else None,
        pressure=pressure if 800 <= pressure <= 1200 else None,
        battery_ok=bit_string[12] == "1",
        bitsum_validated=len(payload) == 8,
    )


def weather_wh25_payload_metadata(reading: WeatherWh25Reading) -> PayloadMetadata:
    """Return protocol-205 entity metadata."""
    return PayloadMetadata(
        {"model": "WH25A" if reading.bitsum_validated else "WH25/WH32B"}
    )


def decode_protocol_205_capture(
    spec, message: SignalDuinoMessage
) -> tuple[str, ...]:
    """Decode protocol 205 or 205.1 from a synchronized `MN` FIFO packet."""
    if message.message_type is not MessageType.MN:
        return ()
    if not 14 <= len(message.data) <= 40 or len(message.data) % 2:
        return ()
    if any(char not in "0123456789ABCDEFabcdef" for char in message.data):
        return ()

    payload = bytes.fromhex(message.data)
    seven_byte_bits = "".join(f"{byte:08b}" for byte in payload[:7])
    if decode_weather_wh25_payload(seven_byte_bits) is None:
        return ()
    if len(payload) >= 8 and payload[7] != 0:
        eight_byte_bits = "".join(f"{byte:08b}" for byte in payload[:8])
        if decode_weather_wh25_payload(eight_byte_bits) is not None:
            return (eight_byte_bits,)
        return ()
    return (seven_byte_bits,)


def weather_wh25_device_identity(
    spec, message, bits: str
) -> DecodedFrame | None:
    """Create protocol-205 sender identity from the immutable sensor ID."""
    reading = decode_weather_wh25_payload(bits)
    if reading is None:
        return None
    return DecodedFrame(
        protocol_id=spec.id,
        encoding="weather205",
        bits=bits,
        address=f"P205#{reading.sensor_id:02X}",
        command=bits,
        display_address=f"SD_WS_205 #{reading.sensor_id:02X}",
    )
