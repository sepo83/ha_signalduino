"""Declarative model for SIGNALduino/RFFHEM protocol definitions."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

PulsePattern = tuple[int, ...]
ProtocolHook = Callable[..., Any]


@dataclass(frozen=True, slots=True)
class PayloadEntitySpec:
    """One Home Assistant entity produced from a protocol payload."""

    kind: str
    value_field: str
    optional: bool = False


@dataclass(frozen=True, slots=True)
class PayloadMetadata:
    """Protocol-specific entity attributes and device-model suffix."""

    attributes: Mapping[str, int | bool | str] = field(default_factory=dict)
    model_suffix: str | None = None


@dataclass(frozen=True, slots=True)
class ProtocolSpec:
    """One protocol definition with optional non-declarative hooks."""

    id: str
    name: str
    comment: str | None = None
    known_freqs_hz: tuple[int, ...] = ()
    encodings: tuple[str, ...] = ()

    clockabs: int | None = None
    clockpos: int | None = None
    clock_tolerance: float = 0.30
    one: PulsePattern | None = None
    zero: PulsePattern | None = None
    float_pattern: PulsePattern | None = None
    sync: PulsePattern | None = None
    start: PulsePattern | None = None
    start2: PulsePattern | None = None
    starti: PulsePattern | None = None
    pre_sync: PulsePattern | None = None
    end: PulsePattern | None = None
    pause: PulsePattern | None = None
    length_min: int | None = None
    length_max: int | None = None
    format: str | None = None
    reconstruct_bit: int | None = None
    padding_bits: int = 0
    remove_zero: int | None = None
    preamble: str | None = None
    postamble: str | None = None
    modulematch: str | None = None

    development_status: str = "experimental"
    enabled_by_default: bool = False
    decoder_priority: int = 100
    exclusive: bool = True
    recommended_roles: tuple[str, ...] = ()
    frame_filter: ProtocolHook | None = None
    capture_decoder: ProtocolHook | None = None
    post_demodulation: ProtocolHook | None = None
    payload_decoder: ProtocolHook | None = None
    payload_entities: tuple[PayloadEntitySpec, ...] = ()
    payload_metadata: ProtocolHook | None = None
    device_identity: ProtocolHook | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)
