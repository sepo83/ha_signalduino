"""RFFHEM protocol 0.1 hooks and declarative decoder adapter."""

from __future__ import annotations

from dataclasses import dataclass

from .models import DecodedFrame
from .protocol_engine import decode_protocol_frames


def weather0_1_device_identity(spec, message, bits: str) -> DecodedFrame | None:
    """Build a CUL_TCM97001 model-aware stable sensor identity."""
    reading = decode_weather0_1_payload(bits)
    if reading is None:
        return None
    return DecodedFrame(
        protocol_id=spec.id,
        encoding="weather0.1",
        bits=bits,
        address=f"P0.1#{reading.model}:{reading.sensor_id:02X}",
        command=bits,
    )


def decode_weather0_1_ms(message: str) -> list[DecodedFrame]:
    """Decode protocol 0.1 through the declarative registry engine."""
    from .protocols import PROTOCOL_REGISTRY

    return decode_protocol_frames(PROTOCOL_REGISTRY["0.1"], message)


def decode_weather0_1_payload(bits: str) -> Weather0_1Reading | None:
    """Decode a SIGNALduino 0.1 frame as RFFHEM CUL_TCM97001 data."""
    if not 24 <= len(bits) <= 32 or any(bit not in "01" for bit in bits):
        return None

    padded = bits.ljust(((len(bits) + 7) // 8) * 8, "0")
    message = f"{int(padded, 2):0{len(padded) // 4}X}00"
    nibbles = [int(character, 16) for character in message]

    if len(nibbles) == 10 and _mebus_crc_ok(nibbles):
        sensor_id = (nibbles[1] << 4) | nibbles[2]
        raw_temperature = (nibbles[3] << 8) | (nibbles[4] << 4) | nibbles[5]
        raw_temperature &= 0x3FF
        if nibbles[3] & 0xC == 0xC:
            raw_temperature = raw_temperature - 0x400
        temperature = raw_temperature / 10
        if not -30 <= temperature <= 60:
            return None
        return Weather0_1Reading(
            sensor_id=sensor_id,
            channel=(nibbles[6] & 0xC) >> 2,
            temperature=temperature,
            humidity=None,
            battery_ok=bool((nibbles[6] & 0x2) >> 1),
            manual_mode=bool(nibbles[6] & 0x1),
            model="Mebus",
        )

    if len(nibbles) == 10:
        sensor_id = (nibbles[0] << 4) | nibbles[1]
        raw_temperature = (nibbles[3] << 8) | (nibbles[4] << 4) | nibbles[5]
        raw_temperature &= 0x7FF
        if nibbles[3] & 0x8:
            raw_temperature = raw_temperature - 0x800
        temperature = raw_temperature / 10
        if not -30 <= temperature <= 60:
            return None
        return Weather0_1Reading(
            sensor_id=sensor_id,
            channel=0,
            temperature=temperature,
            humidity=None,
            battery_ok=bool(nibbles[2] & 0x8),
            manual_mode=bool((nibbles[2] & 0x4) >> 2),
            model="AURIOL",
        )

    return None


def _mebus_crc_ok(nibbles: list[int]) -> bool:
    """Return whether the CUL_TCM97001 Mebus checksum matches."""
    expected = (sum(nibbles[1:7]) - 1) & 0xF
    return nibbles[0] == expected


@dataclass(frozen=True)
class Weather0_1Reading:
    """Values decoded from a CUL_TCM97001-compatible protocol 0.1 frame."""

    sensor_id: int
    channel: int
    temperature: float
    humidity: int | None
    battery_ok: bool
    manual_mode: bool
    model: str
