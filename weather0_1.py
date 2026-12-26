"""RFFHEM protocol 0.1 hooks and declarative decoder adapter."""

from __future__ import annotations

from dataclasses import dataclass

from .models import DecodedFrame
from .protocol_engine import decode_protocol_frames


def weather0_1_device_identity(spec, message, bits: str) -> DecodedFrame:
    """Build the stable sensor address for protocol 0.1."""
    return DecodedFrame(
        protocol_id=spec.id,
        encoding="weather0.1",
        bits=bits,
        address=f"P0.1#{bits[4:12]}",
        command=bits,
    )


def decode_weather0_1_ms(message: str) -> list[DecodedFrame]:
    """Decode protocol 0.1 through the declarative registry engine."""
    from .protocols import PROTOCOL_REGISTRY

    return decode_protocol_frames(PROTOCOL_REGISTRY["0.1"], message)


def decode_weather0_1_payload(bits: str) -> Weather0_1Reading | None:
    """Decode a Mebus/Auriol-style protocol 0.1 payload."""
    if not 24 <= len(bits) <= 32 or any(bit not in "01" for bit in bits):
        return None
    if len(bits) < 28 and len(bits) != 24:
        return None

    sensor_id = int(bits[4:12], 2)
    raw_temperature = int(bits[12:24], 2)
    if raw_temperature & 0x800:
        raw_temperature -= 0x1000
    temperature = raw_temperature / 10
    if not -50 <= temperature <= 80:
        return None

    humidity = int(bits[24:32], 2) if len(bits) == 32 else None
    if humidity is not None and humidity > 110:
        return None

    status = bits[24:28] if len(bits) == 28 else ""
    battery_ok = bool(int(status[1])) if status else True
    manual_mode = bool(int(status[0])) if status else False
    channel = int(status[2:4], 2) + 1 if status else 1

    return Weather0_1Reading(
        sensor_id=sensor_id,
        channel=channel,
        temperature=temperature,
        humidity=humidity,
        battery_ok=battery_ok,
        manual_mode=manual_mode,
    )


@dataclass(frozen=True)
class Weather0_1Reading:
    """Values decoded from a Mebus/Auriol-style protocol 0.1 payload."""

    sensor_id: int
    channel: int
    temperature: float
    humidity: int | None
    battery_ok: bool
    manual_mode: bool
