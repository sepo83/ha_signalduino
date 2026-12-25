"""Protocol-neutral gateway routing and reception pipeline."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

try:
    from .errors import UnsupportedMessageTypeError
    from .itv1 import decode_doorbell_ms
    from .message import parse_signalduino_event_strict
    from .models import DecodedFrame, MessageType, SignalDuinoMessage
    from .protocol_engine import decode_protocol_frames
    from .protocols import PROTOCOL_REGISTRY, decoder_specs
except ImportError:  # pragma: no cover - direct unit-test imports
    from errors import UnsupportedMessageTypeError
    from itv1 import decode_doorbell_ms
    from message import parse_signalduino_event_strict
    from models import DecodedFrame, MessageType, SignalDuinoMessage
    from protocol_engine import decode_protocol_frames
    from protocols import PROTOCOL_REGISTRY, decoder_specs


@dataclass(frozen=True, slots=True)
class ReceptionResult:
    """A routed and decoded gateway reception."""

    message: SignalDuinoMessage
    frames: tuple[DecodedFrame, ...]



def decode_registered_message(message: SignalDuinoMessage) -> tuple[DecodedFrame, ...]:
    """Decode a parsed message in explicit registry priority order."""
    if message.message_type is not MessageType.MS:
        return ()

    for spec in decoder_specs():
        if spec.id == "0" or spec.device_identity is None:
            continue
        frames = decode_protocol_frames(spec, message)
        if frames:
            return tuple(frames)

    # Protocol 0 intentionally remains an opt-in compatibility fallback. It is
    # not part of the declarative engine and is still filtered by the whitelist
    # in the platform processing stage.
    fallback = decode_doorbell_ms(message.raw)
    return tuple(
        DecodedFrame(
            protocol_id="0",
            encoding=frame.encoding,
            bits=frame.bits,
            address=frame.address,
            command=frame.command,
        )
        for frame in fallback
    )



def receive_signalduino_event(
    data: Mapping[str, Any], expected_source_id: str
) -> ReceptionResult | None:
    """Route, parse, and decode an ESPHome event for one configured gateway."""
    if data.get("source_id") != expected_source_id:
        return None

    message = parse_signalduino_event_strict(data)
    if message.message_type is not MessageType.MS:
        raise UnsupportedMessageTypeError(
            f"Unsupported SignalDuino message type: {message.message_type.value}"
        )

    return ReceptionResult(message, decode_registered_message(message))



def frame_has_payload_decoder(frame: DecodedFrame) -> bool:
    """Return whether the frame's protocol owns a payload decoder."""
    spec = PROTOCOL_REGISTRY.get(frame.protocol_id)
    return spec is not None and spec.payload_decoder is not None



def decode_frame_payload(frame: DecodedFrame) -> Any | None:
    """Decode a frame through its registered protocol payload hook."""
    spec = PROTOCOL_REGISTRY.get(frame.protocol_id)
    if spec is None or spec.payload_decoder is None:
        return None
    return spec.payload_decoder(frame.bits)
