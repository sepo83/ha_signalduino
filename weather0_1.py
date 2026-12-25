"""RFFHEM protocol 0.1 hooks and declarative decoder adapter."""

from __future__ import annotations

from dataclasses import dataclass

try:
    from .models import DecodedFrame
    from .protocol_engine import decode_protocol_frames
except ImportError:  # pragma: no cover - direct unit-test imports
    from models import DecodedFrame
    from protocol_engine import decode_protocol_frames


def weather0_1_device_identity(spec, message, bits: str) -> DecodedFrame:
    """Build the stable sensor address for protocol 0.1."""
    return DecodedFrame(
        protocol_id=spec.id,
        encoding="weather0.1",
        bits=bits,
        address=f"P0.1#{bits[:8]}",
        command=bits,
    )


def decode_weather0_1_ms(message: str) -> list[DecodedFrame]:
    """Decode protocol 0.1 through the declarative registry engine."""
    try:
        from .protocols import PROTOCOL_REGISTRY
    except ImportError:  # pragma: no cover - direct unit-test imports
        from protocols import PROTOCOL_REGISTRY

    return decode_protocol_frames(PROTOCOL_REGISTRY["0.1"], message)


def decode_weather0_1_payload(bits: str) -> Weather0_1Reading | None:
    """Decode a Mebus/Auriol-style protocol 0.1 payload."""
    if not 24 <= len(bits) <= 32 or any(bit not in "01" for bit in bits):
        return None

    padded = bits.ljust(32, "0")
    sensor_id = int(padded[:8], 2)
    battery_ok = bool(int(padded[8]))
    channel = int(padded[10:12], 2) + 1
    raw_temperature = int(padded[12:24], 2)
    if raw_temperature & 0x800:
        raw_temperature -= 0x1000
    temperature = raw_temperature / 10
    if not -50 <= temperature <= 80:
        return None

    humidity = int(padded[24:32], 2) if len(bits) >= 32 else None
    if humidity is not None and humidity > 110:
        return None

    return Weather0_1Reading(
        sensor_id=sensor_id,
        channel=channel,
        temperature=temperature,
        humidity=humidity,
        battery_ok=battery_ok,
        manual_mode=bool(int(padded[9])),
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
