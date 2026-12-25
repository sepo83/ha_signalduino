"""Learning-window state and candidate-device processing."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

try:
    from .const import CONF_APPROVED_DEVICES, CONF_PENDING_DEVICES
    from .device_options import matching_approved_device_key
    from .models import DecodedFrame
except ImportError:  # pragma: no cover - direct unit-test imports
    from const import CONF_APPROVED_DEVICES, CONF_PENDING_DEVICES
    from device_options import matching_approved_device_key
    from models import DecodedFrame

LearningDisposition = Literal["approved", "candidate", "ignored"]


@dataclass(frozen=True, slots=True)
class LearningDecision:
    """Result of classifying one decoded frame for learning or use."""

    disposition: LearningDisposition
    matched_device_key: str | None = None
    updated_options: dict[str, Any] | None = None
    is_new_candidate: bool = False



def learning_is_active(runtime: object, now: float) -> bool:
    """Return whether the bounded learning window is active."""
    learning_until = (
        runtime.get("learning_until", 0.0)
        if isinstance(runtime, Mapping)
        else getattr(runtime, "learning_until", 0.0)
    )
    return isinstance(learning_until, (int, float)) and float(learning_until) > now



def start_learning(runtime: Any, duration: float, now: float) -> float:
    """Start a learning window and notify runtime listeners."""
    learning_until = now + duration
    runtime.learning_until = learning_until
    runtime.notify_learning_listeners()
    return learning_until



def stop_learning(runtime: Any) -> bool:
    """Stop an active or expired learning window and notify listeners."""
    if runtime.learning_until == 0.0:
        return False
    runtime.learning_until = 0.0
    runtime.notify_learning_listeners()
    return True



def expire_learning(runtime: Any, now: float) -> bool:
    """Expire a completed learning window, returning whether it changed."""
    if runtime.learning_until > 0.0 and runtime.learning_until <= now:
        return stop_learning(runtime)
    return False



def process_decoded_frame(
    frame: DecodedFrame,
    options: Mapping[str, Any],
    runtime: object,
    now: float,
) -> LearningDecision:
    """Classify a frame as approved, candidate, or inactive/unknown."""
    approved = dict(options.get(CONF_APPROVED_DEVICES, {}))
    matched_key = matching_approved_device_key(
        approved, frame.device_key, frame.encoding, frame.bits
    )
    if matched_key is not None:
        return LearningDecision("approved", matched_device_key=matched_key)

    if not learning_is_active(runtime, now):
        return LearningDecision("ignored")

    pending = dict(options.get(CONF_PENDING_DEVICES, {}))
    is_new = frame.device_key not in pending
    pending[frame.device_key] = {
        "protocol_id": frame.protocol_id,
        "encoding": frame.encoding,
        "address": frame.address,
        "command": frame.command,
        "raw_bits": frame.bits,
        "name": None,
        "role": None,
        "area_id": None,
    }
    updated_options = dict(options)
    updated_options[CONF_PENDING_DEVICES] = pending
    return LearningDecision(
        "candidate",
        matched_device_key=frame.device_key,
        updated_options=updated_options,
        is_new_candidate=is_new,
    )
