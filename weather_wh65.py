"""Fine Offset WH24/WH65 868 MHz FSK payload decoder."""

# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from dataclasses import dataclass

from .fine_offset import crc8
from .models import DecodedFrame, MessageType, SignalDuinoMessage
from .protocol_model import PayloadMetadata

_UVI_UPPER = (432, 851, 1210, 1570, 2017, 2450, 2761, 3100, 3512, 3918, 4277, 4650, 5029)


@dataclass(frozen=True)
class WeatherWh65Reading:
    """Values decoded from a Fine Offset WH65 17-byte FSK frame."""

    sensor_id: int
    temperature: float | None
    humidity: int | None
    wind_direction: int | None
    wind_speed: float | None
    gust_speed: float | None
    rainfall: float
    uv_raw: int | None
    uv_index: int | None
    illuminance: float | None
    battery_ok: bool


class WeatherWh65PayloadError(ValueError):
    """WH65 payload length or integrity validation failed."""


def _payload_bytes(bits: str) -> bytes:
    if len(bits) not in (128, 136) or any(bit not in "01" for bit in bits):
        raise WeatherWh65PayloadError("Protocol 204 payload must contain 16 or 17 bytes")
    payload = bytes(int(bits[index:index + 8], 2) for index in range(0, len(bits), 8))
    if payload[0] != 0x24:
        raise WeatherWh65PayloadError("Protocol 204 family byte is not 0x24")
    if crc8(payload[:15]) != payload[15]:
        raise WeatherWh65PayloadError("Protocol 204 CRC mismatch")
    return payload


def decode_weather_wh65_payload(bits: str) -> WeatherWh65Reading | None:
    """Decode a checksum-validated Fine Offset WH65 frame."""
    try:
        payload = _payload_bytes(bits)
    except WeatherWh65PayloadError:
        return None

    wind_direction_raw = payload[2] | ((payload[3] & 0x80) << 1)
    temperature_raw = ((payload[3] & 0x07) << 8) | payload[4]
    wind_speed_raw = payload[6] | ((payload[3] & 0x10) << 4)
    gust_speed_raw = payload[7]
    rainfall_raw = (payload[8] << 8) | payload[9]
    uv_raw = (payload[10] << 8) | payload[11]
    light_raw = (payload[12] << 16) | (payload[13] << 8) | payload[14]

    uv_index = None
    if uv_raw != 0xFFFF:
        uv_index = next(
            (index for index, upper in enumerate(_UVI_UPPER) if uv_raw <= upper),
            13,
        )

    return WeatherWh65Reading(
        sensor_id=payload[1],
        temperature=(None if temperature_raw == 0x7FF else (temperature_raw - 400) / 10),
        humidity=None if payload[5] > 100 else payload[5],
        wind_direction=(
            None if wind_direction_raw == 0x1FF or wind_direction_raw > 359
            else wind_direction_raw
        ),
        wind_speed=(None if wind_speed_raw == 0x1FF else wind_speed_raw * 0.06375),
        gust_speed=None if gust_speed_raw == 0xFF else gust_speed_raw * 0.51,
        rainfall=rainfall_raw * 0.254,
        uv_raw=None if uv_raw == 0xFFFF else uv_raw,
        uv_index=uv_index,
        illuminance=None if light_raw == 0xFFFFFF else light_raw * 0.1,
        battery_ok=bool(payload[3] & 0x08),
    )


def weather_wh65_payload_metadata(reading: WeatherWh65Reading) -> PayloadMetadata:
    """Return protocol-204 entity metadata."""
    return PayloadMetadata({"model": "WH65B"})


def decode_protocol_204_capture(spec, message: SignalDuinoMessage) -> tuple[str, ...]:
    """Decode a SIGNALduino `MN` FIFO packet already aligned after sync `2DD4`."""
    if message.message_type is not MessageType.MN:
        return ()
    if not 32 <= len(message.data) <= 40 or len(message.data) % 2:
        return ()
    if any(char not in "0123456789ABCDEFabcdef" for char in message.data):
        return ()
    payload = bytes.fromhex(message.data)[:17]
    bits = "".join(f"{byte:08b}" for byte in payload)
    return (bits,) if decode_weather_wh65_payload(bits) is not None else ()


def weather_wh65_device_identity(spec, message, bits: str) -> DecodedFrame | None:
    """Create the protocol-204 sender identity from the immutable ID byte."""
    reading = decode_weather_wh65_payload(bits)
    if reading is None:
        return None
    return DecodedFrame(
        protocol_id=spec.id,
        encoding="weather204",
        bits=bits,
        address=f"P204#{reading.sensor_id:02X}",
        command=bits,
        display_address=f"SD_WS_204 #{reading.sensor_id:02X}",
    )


def decode_weather_wh65_mn(message: str) -> list[DecodedFrame]:
    """Decode protocol 204 through the registered capture hook."""
    from .protocol_engine import decode_protocol_frames
    from .protocols import PROTOCOL_REGISTRY

    return decode_protocol_frames(PROTOCOL_REGISTRY["204"], message)
