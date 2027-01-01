"""Fine Offset WH31/DP50 868 MHz FSK payload decoder."""

# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from dataclasses import dataclass

from .fine_offset import crc8
from .models import DecodedFrame, MessageType, SignalDuinoMessage
from .protocol_model import PayloadMetadata

WH31_FAMILY_CODES = (0x30, 0x37)


@dataclass(frozen=True)
class WeatherWh31Reading:
    """Values decoded from a Fine Offset WH31 seven-byte FSK frame."""

    sensor_id: int
    channel: int
    temperature: float | None
    humidity: int | None
    battery_ok: bool


class WeatherWh31PayloadError(ValueError):
    """WH31 payload length or integrity validation failed."""


def _payload_bytes(bits: str) -> bytes:
    if len(bits) != 56 or any(bit not in "01" for bit in bits):
        raise WeatherWh31PayloadError("Protocol 125 payload must contain seven bytes")
    payload = bytes(int(bits[index:index + 8], 2) for index in range(0, 56, 8))
    if payload[0] not in WH31_FAMILY_CODES:
        raise WeatherWh31PayloadError("Protocol 125 family byte is unsupported")
    if crc8(payload[:5]) != payload[5]:
        raise WeatherWh31PayloadError("Protocol 125 CRC mismatch")
    if (sum(payload[:6]) & 0xFF) != payload[6]:
        raise WeatherWh31PayloadError("Protocol 125 checksum mismatch")
    return payload


def decode_weather_wh31_payload(bits: str) -> WeatherWh31Reading | None:
    """Decode a CRC- and checksum-validated Fine Offset WH31 frame."""
    try:
        payload = _payload_bytes(bits)
    except WeatherWh31PayloadError:
        return None

    bit_string = "".join(f"{byte:08b}" for byte in payload)
    channel = int(bit_string[17:20], 2) + 1
    temperature = (int(bit_string[22:32], 2) - 400) / 10

    return WeatherWh31Reading(
        sensor_id=payload[1],
        channel=channel,
        temperature=temperature if -40 <= temperature <= 80 else None,
        humidity=payload[4] if payload[4] <= 100 else None,
        battery_ok=bit_string[20] == "0",
    )


def weather_wh31_payload_metadata(reading: WeatherWh31Reading) -> PayloadMetadata:
    """Return protocol-125 entity metadata."""
    return PayloadMetadata(
        {"model": "WH31/DP50", "channel": reading.channel},
        f" / channel {reading.channel}",
    )


def decode_protocol_125_capture(spec, message: SignalDuinoMessage) -> tuple[str, ...]:
    """Decode a SIGNALduino `MN` FIFO packet already aligned after sync `2DD4`."""
    if message.message_type is not MessageType.MN:
        return ()
    if not 14 <= len(message.data) <= 40 or len(message.data) % 2:
        return ()
    if any(char not in "0123456789ABCDEFabcdef" for char in message.data):
        return ()
    payload = bytes.fromhex(message.data)[:7]
    bits = "".join(f"{byte:08b}" for byte in payload)
    return (bits,) if decode_weather_wh31_payload(bits) is not None else ()


def weather_wh31_device_identity(spec, message, bits: str) -> DecodedFrame | None:
    """Create protocol-125 sender identity from the immutable sensor ID."""
    reading = decode_weather_wh31_payload(bits)
    if reading is None:
        return None
    return DecodedFrame(
        protocol_id=spec.id,
        encoding="weather125",
        bits=bits,
        address=f"P125#{reading.sensor_id:02X}:CH{reading.channel}",
        command=bits,
        display_address=(
            f"SD_WS_125 #{reading.sensor_id:02X} / channel {reading.channel}"
        ),
    )


def decode_weather_wh31_mn(message: str) -> list[DecodedFrame]:
    """Decode protocol 125 through the registered capture hook."""
    from .protocol_engine import decode_protocol_frames
    from .protocols import PROTOCOL_REGISTRY

    return decode_protocol_frames(PROTOCOL_REGISTRY["125"], message)
