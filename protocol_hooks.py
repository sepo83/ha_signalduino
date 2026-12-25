"""Protocol-specific device identity hooks for registered decoders."""

from __future__ import annotations

try:
    from .models import DecodedFrame
except ImportError:  # pragma: no cover - direct unit-test imports
    from models import DecodedFrame

_TRISTATE = {"00": "0", "11": "1", "01": "F"}


def itv1_device_identity(spec, message, bits: str) -> DecodedFrame:
    """Build an explicit frame and stable PT2262/EV1527 identity."""
    trits = [_TRISTATE.get(bits[index : index + 2]) for index in range(0, len(bits), 2)]
    if all(trit is not None for trit in trits):
        trit_values = [trit for trit in trits if trit is not None]
        return DecodedFrame(
            protocol_id=spec.id,
            encoding="pt2262",
            bits=bits,
            address="".join(trit_values[:8]),
            command="".join(trit_values[8:]),
        )

    return DecodedFrame(
        protocol_id=spec.id,
        encoding="ev1527",
        bits=bits,
        address=bits[:20],
        command=bits[20:],
    )


def freetec32_1_device_identity(spec, message, bits: str) -> DecodedFrame:
    """Build the stable P32 device address after generic demodulation."""
    code = int(bits, 2)
    return DecodedFrame(
        protocol_id=spec.id,
        encoding="doorbell32.1",
        bits=bits,
        address=f"P32#{code:06X}",
        command=bits,
    )


def doorbell41_device_identity(spec, message, bits: str) -> DecodedFrame:
    """Build stable protocol-41 address and command fields."""
    return DecodedFrame(
        protocol_id=spec.id,
        encoding="doorbell41",
        bits=bits,
        address=f"P41#{bits[:16]}",
        command=bits[16:32],
    )
