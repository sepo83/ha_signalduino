"""RFFHEM protocol 0.4 hooks and declarative decoder adapter."""

from __future__ import annotations

from dataclasses import dataclass

try:
    from .models import DecodedFrame
    from .protocol_engine import decode_protocol_frames
except ImportError:  # pragma: no cover - direct unit-test imports
    from models import DecodedFrame
    from protocol_engine import decode_protocol_frames


def weather0_4_device_identity(spec, message, bits: str) -> DecodedFrame:
    """Build the stable sensor address for protocol 0.4."""
    return DecodedFrame(
        protocol_id=spec.id,
        encoding="weather0.4",
        bits=bits,
        address=f"P0.4#{bits[:8]}",
        command=bits,
    )


def decode_weather0_4_ms(message: str) -> list[DecodedFrame]:
    """Decode protocol 0.4 through the declarative registry engine."""
    try:
        from .protocols import PROTOCOL_REGISTRY
    except ImportError:  # pragma: no cover - direct unit-test imports
        from protocols import PROTOCOL_REGISTRY

    return decode_protocol_frames(PROTOCOL_REGISTRY["0.4"], message)


def decode_weather0_4_payload(bits: str) -> Weather0_4Reading | None:
    """Decode a registered 32–36-bit frame using its 32-bit AURIOL payload."""
    if not 32 <= len(bits) <= 36 or any(bit not in "01" for bit in bits):
        return None

    payload = bits[:32] + "00000000"
    sensor_id = int(payload[:8], 2)
    status = int(payload[8:12], 2)
    raw_temperature = int(payload[12:24], 2) & 0x7FF
    if int(payload[12:16], 2) & 0x8:
        raw_temperature -= 0x800
    temperature = raw_temperature / 10
    if not -30 <= temperature <= 60:
        return None

    trend_code = int(payload[28:32], 2) & 0x3
    trend = {1: "falling", 2: "rising"}.get(trend_code, "steady")
    return Weather0_4Reading(
        sensor_id=sensor_id,
        temperature=temperature,
        battery_ok=bool(status & 0x8),
        manual_mode=bool(status & 0x4),
        trend=trend,
    )


@dataclass(frozen=True)
class Weather0_4Reading:
    """Values decoded by CUL_TCM97001 from an Auriol 0.4 payload."""

    sensor_id: int
    temperature: float
    battery_ok: bool
    manual_mode: bool
    trend: str
