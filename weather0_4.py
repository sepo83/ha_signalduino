"""RFFHEM protocol 0.4 hooks and declarative decoder adapter."""

from __future__ import annotations

try:
    from .itv1 import IntertechnoFrame
    from .models import DecodedFrame
    from .protocol_engine import decode_protocol_frames
except ImportError:  # pragma: no cover - direct unit-test imports
    from itv1 import IntertechnoFrame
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


def decode_weather0_4_ms(message: str) -> list[IntertechnoFrame]:
    """Decode protocol 0.4 through the declarative registry engine."""
    try:
        from .protocols import PROTOCOL_REGISTRY
    except ImportError:  # pragma: no cover - direct unit-test imports
        from protocols import PROTOCOL_REGISTRY

    return [
        IntertechnoFrame(
            bits=frame.bits,
            encoding=frame.encoding,
            address=frame.address,
            command=frame.command,
        )
        for frame in decode_protocol_frames(PROTOCOL_REGISTRY["0.4"], message)
    ]
