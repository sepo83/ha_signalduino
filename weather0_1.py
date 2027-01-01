"""RFFHEM protocol 0.1 hooks and declarative decoder adapter."""

# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from dataclasses import dataclass

from .models import DecodedFrame
from .protocol_engine import decode_protocol_frames
from .protocol_model import PayloadMetadata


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
    """Decode a SIGNALduino 0.1 frame using CUL_TCM97001 model behavior."""
    if not 24 <= len(bits) <= 32 or any(bit not in "01" for bit in bits):
        return None

    padded = bits.ljust(((len(bits) + 7) // 8) * 8, "0")
    message = f"{int(padded, 2):0{len(padded) // 4}X}00"
    nibbles = tuple(int(character, 16) for character in message)

    if len(bits) == 24:
        return _decode_abs700(nibbles)
    if len(nibbles) != 10:
        return None
    if _mebus_crc_ok(nibbles):
        mebus = _decode_mebus(nibbles)
        if mebus is not None:
            return mebus
    return _decode_auriol(nibbles)


def weather0_1_payload_metadata(reading: Weather0_1Reading) -> PayloadMetadata:
    """Return protocol-0.1 entity metadata."""
    attributes: dict[str, int | bool | str] = {"model": reading.model}
    if reading.channel is not None:
        attributes["channel"] = reading.channel
    if reading.trend is not None:
        attributes["trend"] = reading.trend
    return PayloadMetadata(attributes)


def _valid_temperature(temperature: float) -> bool:
    return -30 <= temperature <= 60


def _decode_abs700(nibbles: tuple[int, ...]) -> Weather0_1Reading | None:
    """Decode the first CUL_TCM97001 branch for 24-bit messages."""
    if len(nibbles) != 8:
        return None
    temperature = ((nibbles[2] << 4) | nibbles[3]) & 0x7F
    temperature += nibbles[5] / 10
    if nibbles[2] & 0x8:
        temperature = -temperature
    if not _valid_temperature(temperature):
        return None
    return Weather0_1Reading(
        model="ABS700",
        sensor_id=(nibbles[0] << 4) | nibbles[1],
        channel=None,
        temperature=temperature,
        humidity=None,
        battery_ok=not bool(nibbles[4] & 0x8),
        manual_mode=bool(nibbles[4] & 0x4),
        trend=None,
    )


def decode_weather0_1_tcm97_payload(bits: str) -> Weather0_1Reading | None:
    """Decode the explicit CUL_TCM97001 TCM97 branch for a 24-bit frame."""
    if not len(bits) == 24 or any(bit not in "01" for bit in bits):
        return None
    padded = f"{int(bits, 2):06X}00"
    nibbles = tuple(int(character, 16) for character in padded)
    raw_temperature = ((nibbles[3] << 8) | (nibbles[4] << 4) | nibbles[5]) >> 2
    raw_temperature &= 0xFFFF
    if (nibbles[2] & 0x3) == 0x3:
        raw_temperature = -(((~raw_temperature) & 0x03FF) + 1)
    temperature = raw_temperature / 10
    if not _valid_temperature(temperature):
        return None
    return Weather0_1Reading(
        model="TCM97...",
        sensor_id=(nibbles[0] << 4) | nibbles[1],
        channel=None,
        temperature=temperature,
        humidity=None,
        battery_ok=not bool(nibbles[2] & 0x4),
        manual_mode=bool(nibbles[5] & 0x1),
        trend=None,
    )


def _mebus_crc_ok(nibbles: tuple[int, ...]) -> bool:
    if len(nibbles) != 10:
        return False
    expected = (sum(nibbles[1:7]) - 1) & 0xF
    return nibbles[0] == expected


def _decode_mebus(nibbles: tuple[int, ...]) -> Weather0_1Reading | None:
    raw_temperature = (nibbles[3] << 8) | (nibbles[4] << 4) | nibbles[5]
    raw_temperature &= 0x3FF
    if nibbles[3] & 0xC == 0xC:
        raw_temperature -= 0x400
    temperature = raw_temperature / 10
    if not _valid_temperature(temperature):
        return None
    return Weather0_1Reading(
        model="Mebus",
        sensor_id=(nibbles[1] << 4) | nibbles[2],
        channel=(nibbles[6] & 0xC) >> 2,
        temperature=temperature,
        humidity=None,
        battery_ok=bool((nibbles[6] & 0x2) >> 1),
        manual_mode=bool(nibbles[6] & 0x1),
        trend=None,
    )


def _decode_auriol(nibbles: tuple[int, ...]) -> Weather0_1Reading | None:
    raw_temperature = (nibbles[3] << 8) | (nibbles[4] << 4) | nibbles[5]
    if raw_temperature & 0x800:
        temperature = -(((~(raw_temperature & 0x7FF)) & 0x7FF) + 1) / 10
    else:
        temperature = (raw_temperature & 0x7FF) / 10
    if not _valid_temperature(temperature):
        return None
    return Weather0_1Reading(
        model="AURIOL",
        sensor_id=(nibbles[0] << 4) | nibbles[1],
        channel=0,
        temperature=temperature,
        humidity=None,
        battery_ok=bool(nibbles[2] & 0x8),
        manual_mode=bool(nibbles[2] & 0x4),
        trend={1: "falling", 2: "rising"}.get(nibbles[7] & 0x3, "steady"),
    )


@dataclass(frozen=True, slots=True)
class Weather0_1Reading:
    """Values decoded by CUL_TCM97001 for a protocol 0.1 payload."""

    model: str
    sensor_id: int
    channel: int | None
    temperature: float
    humidity: None
    battery_ok: bool
    manual_mode: bool | None
    trend: str | None
