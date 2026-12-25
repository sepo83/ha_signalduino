"""Protocol-neutral gateway routing and reception pipeline."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from time import monotonic
from typing import Any, Literal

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
    duplicate: bool = False
    frequency_mismatch: bool = False


FrameDestination = Literal["payload", "event"]


def decode_registered_message(message: SignalDuinoMessage) -> tuple[DecodedFrame, ...]:
    """Decode a parsed message in explicit registry priority order."""
    if message.message_type is not MessageType.MS:
        return ()

    for spec in decoder_specs(message.gateway_frequency_hz):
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


def _reception_key(message: SignalDuinoMessage) -> tuple[str, str, str]:
    """Build a gateway/type-specific fingerprint, excluding transient RSSI."""
    patterns = ",".join(
        f"{index}:{duration}" for index, duration in sorted(message.patterns.items())
    )
    structure = (
        f"{patterns}|D={message.data}|CP={message.clock_pattern}|"
        f"SP={message.sync_pattern}|O={int(message.overflow)}"
    )
    return (message.source_id or "", message.message_type.value, structure)


def reception_is_duplicate(
    message: SignalDuinoMessage,
    recent_receptions: dict[tuple[str, str, str], float],
    now: float,
    window_seconds: float = 0.4,
) -> bool:
    """Return whether the same gateway/type structure arrived in the window."""
    expired = [
        key
        for key, observed_at in recent_receptions.items()
        if now - observed_at >= window_seconds
    ]
    for key in expired:
        recent_receptions.pop(key, None)

    key = _reception_key(message)
    observed_at = recent_receptions.get(key)
    recent_receptions[key] = now
    return observed_at is not None and now - observed_at < window_seconds


def receive_signalduino_event(
    data: Mapping[str, Any],
    expected_source_id: str,
    recent_receptions: dict[tuple[str, str, str], float] | None = None,
    now: float | None = None,
    expected_frequency_hz: int | None = None,
) -> ReceptionResult | None:
    """Route, parse, and decode an ESPHome event for one configured gateway."""
    if data.get("source_id") != expected_source_id:
        return None

    message = parse_signalduino_event_strict(data)
    if message.message_type is not MessageType.MS:
        raise UnsupportedMessageTypeError(
            f"Unsupported SignalDuino message type: {message.message_type.value}"
        )

    frequency_mismatch = (
        expected_frequency_hz is not None
        and message.gateway_frequency_hz is not None
        and message.gateway_frequency_hz != expected_frequency_hz
    )
    if frequency_mismatch:
        message = replace(message, gateway_frequency_hz=expected_frequency_hz)

    if recent_receptions is not None and reception_is_duplicate(
        message,
        recent_receptions,
        monotonic() if now is None else now,
    ):
        return ReceptionResult(message, (), duplicate=True, frequency_mismatch=frequency_mismatch)

    return ReceptionResult(
        message,
        decode_registered_message(message),
        frequency_mismatch=frequency_mismatch,
    )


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


def dispatch_approved_frame(
    frame: DecodedFrame,
    device_key: str,
    runtime: Any,
) -> FrameDestination:
    """Publish payload frames or route non-payload frames to event entities."""
    if not frame_has_payload_decoder(frame):
        return "event"

    payload = decode_frame_payload(frame)
    if payload is not None:
        runtime.publish_payload(device_key, payload)
    return "payload"
