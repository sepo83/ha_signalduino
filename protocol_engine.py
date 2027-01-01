"""Generic SIGNALduino pulse-pattern demodulation engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .message import parse_signalduino_message
from .models import DecodedFrame, SignalDuinoMessage
from .protocol_model import ProtocolSpec

if TYPE_CHECKING:
    from .models import DecodedFrame


@dataclass(frozen=True, slots=True)
class DemodulatedFrame:
    """A generic bit frame before protocol-specific payload decoding."""

    protocol_id: str
    bits: str
    message: SignalDuinoMessage


@dataclass(frozen=True, slots=True)
class DecodeResult:
    """Resolved decoder output plus any competing protocol matches."""

    frames: tuple[DemodulatedFrame, ...] = ()
    protocol_ids: tuple[str, ...] = ()

    @property
    def ambiguous(self) -> bool:
        """Return whether more than one protocol produced candidates."""
        return len(set(self.protocol_ids)) > 1


def _sequence_for(message: SignalDuinoMessage) -> tuple[int, ...] | None:
    try:
        return tuple(int(char, 16) for char in message.data)
    except ValueError:
        return None


def _matches_pattern(duration: int, factor: int, clock: float, tolerance: float) -> bool:
    expected = factor * clock
    return abs(duration - expected) <= max(abs(expected) * tolerance, clock * 0.15)


def _pattern_pairs(
    message: SignalDuinoMessage,
    expected: tuple[int, ...],
    clock: float,
    tolerance: float,
) -> set[tuple[int, ...]]:
    if len(expected) != 2:
        return set()
    return {
        (first, second)
        for first, first_duration in message.patterns.items()
        if _matches_pattern(first_duration, expected[0], clock, tolerance)
        for second, second_duration in message.patterns.items()
        if _matches_pattern(second_duration, expected[1], clock, tolerance)
    }


def _resolve_clock(spec: ProtocolSpec, message: SignalDuinoMessage) -> float | None:
    if spec.clockabs is not None and spec.clockabs > 0:
        if message.clock_pattern is not None and message.clock_pattern in message.patterns:
            observed = message.patterns[message.clock_pattern]
            allowed = spec.clockabs * spec.clock_tolerance
            if abs(observed - spec.clockabs) > max(allowed, 1):
                return None
        return float(spec.clockabs)

    if message.clock_pattern is not None and message.clock_pattern in message.patterns:
        clock = message.patterns[message.clock_pattern]
    else:
        positive = [duration for duration in message.patterns.values() if duration > 0]
        clock = min(positive) if positive else 0

    if clock <= 0:
        return None
    return float(clock)


def demodulate_protocol(
    spec: ProtocolSpec, message: SignalDuinoMessage | str
) -> list[DemodulatedFrame]:
    """Demodulate all matching frames for one declarative protocol."""
    parsed = parse_signalduino_message(message) if isinstance(message, str) else message
    if parsed is None:
        return []
    if parsed.overflow and spec.metadata.get("reject_overflow", False):
        return []
    if spec.frame_filter is not None and not spec.frame_filter(spec, parsed):
        return []
    if spec.capture_decoder is not None:
        decoded = spec.capture_decoder(spec, parsed)
        frames = []
        seen: set[str] = set()
        for bits in decoded or ():
            if not isinstance(bits, str) or not bits or any(bit not in "01" for bit in bits):
                continue
            if spec.length_min is not None and len(bits) < spec.length_min:
                continue
            if spec.length_max is not None and len(bits) > spec.length_max:
                continue
            if spec.metadata.get("deduplicate_frames", True) and bits in seen:
                continue
            seen.add(bits)
            frames.append(DemodulatedFrame(spec.id, bits, parsed))
        return frames
    if parsed.message_type.value != "MS":
        return []
    if spec.zero is None or spec.one is None or spec.sync is None:
        return []

    clock = _resolve_clock(spec, parsed)
    if clock is None:
        return []
    sequence = _sequence_for(parsed)
    if sequence is None:
        return []

    zero_pairs = _pattern_pairs(parsed, spec.zero, clock, spec.clock_tolerance)
    one_pairs = _pattern_pairs(parsed, spec.one, clock, spec.clock_tolerance)
    sync_pairs = _pattern_pairs(parsed, spec.sync, clock, spec.clock_tolerance)
    if not sync_pairs:
        return []

    starts = [
        index
        for index in range(0, len(sequence) - 1, 2)
        if (sequence[index], sequence[index + 1]) in sync_pairs
    ]
    frames: list[DemodulatedFrame] = []
    seen: set[str] = set()
    deduplicate_frames = bool(spec.metadata.get("deduplicate_frames", True))
    for start, next_start in zip(starts, starts[1:] + [len(sequence)]):
        pairs = sequence[start + 2 : next_start]
        if len(pairs) % 2:
            continue

        bits: list[str] = []
        for index in range(0, len(pairs), 2):
            pair = (pairs[index], pairs[index + 1])
            if pair in zero_pairs:
                bits.append("0")
            elif pair in one_pairs:
                bits.append("1")
            else:
                bits.clear()
                break

        bit_string = "".join(bits)
        if spec.post_demodulation is not None:
            bit_string = spec.post_demodulation(spec, parsed, bit_string) or ""
        if spec.padding_bits:
            bit_string = bit_string[spec.padding_bits :]
        if spec.reconstruct_bit is not None:
            bit_string += str(spec.reconstruct_bit)
        bit_count = len(bit_string)
        if spec.length_min is not None and bit_count < spec.length_min:
            continue
        if spec.length_max is not None and bit_count > spec.length_max:
            continue
        if deduplicate_frames:
            if bit_string in seen:
                continue
            seen.add(bit_string)
        frames.append(DemodulatedFrame(spec.id, bit_string, parsed))

    return frames


def demodulate_registered(
    message: SignalDuinoMessage | str,
    specs: tuple[ProtocolSpec, ...],
) -> list[DemodulatedFrame]:
    """Demodulate using registry order, preserving decoder priority."""
    frames: list[DemodulatedFrame] = []
    for spec in specs:
        frames.extend(demodulate_protocol(spec, message))
    return frames


def resolve_registered(
    message: SignalDuinoMessage | str,
    specs: tuple[ProtocolSpec, ...],
) -> DecodeResult:
    """Resolve overlapping matches according to explicit decoder priority."""
    ordered_specs = sorted(specs, key=lambda spec: spec.decoder_priority)
    matches = [
        (spec, demodulated)
        for spec in ordered_specs
        if (demodulated := demodulate_protocol(spec, message))
    ]
    if not matches:
        return DecodeResult()

    selected_spec, selected_frames = matches[0]
    competing_ids = tuple(spec.id for spec, _ in matches)
    selected_frames = (
        selected_frames
        if selected_spec.exclusive
        else [frame for _, frames in matches for frame in frames]
    )
    return DecodeResult(tuple(selected_frames), competing_ids)


def decode_protocol_frames(
    spec: ProtocolSpec,
    message: SignalDuinoMessage | str,
) -> list[DecodedFrame]:
    """Apply the protocol identity hook after generic bit demodulation."""
    if spec.device_identity is None:
        return []
    frames: list[DecodedFrame] = []
    for demodulated in demodulate_protocol(spec, message):
        decoded = spec.device_identity(spec, demodulated.message, demodulated.bits)
        if isinstance(decoded, DecodedFrame):
            frames.append(decoded)
    return frames
