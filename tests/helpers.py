"""Pure test helpers for SignalDuino serial message construction."""

from collections.abc import Sequence

from ha_signalduino.models import DecodedFrame
from ha_signalduino.protocol_engine import decode_protocol_frames
from ha_signalduino.protocols import PROTOCOL_REGISTRY

SIGNALDUINO_MAX_PATTERNS = 8
SIGNALDUINO_MAX_PULSES = 254


def encode_itv1_bits(bits: str, clock: int = 300) -> list[int]:
    """Encode protocol-3 fixture bits as signed pulse timings."""
    timings = [clock, -(31 * clock)]
    for bit in bits:
        timings.extend(
            (3 * clock, -clock) if bit == "1" else (clock, -(3 * clock))
        )
    return timings


def timings_to_ms(timings: Sequence[int]) -> str | None:
    """Format signed raw timings as a compact SignalDuino MS fixture message."""
    pulses = [int(pulse) for pulse in timings if pulse]
    if len(pulses) < 40:
        return None

    overflow = len(pulses) > SIGNALDUINO_MAX_PULSES
    pulses = pulses[:SIGNALDUINO_MAX_PULSES]
    patterns: list[int] = []
    counts: list[int] = []
    sequence: list[int] = []

    for pulse in pulses:
        pattern_index = next(
            (
                index
                for index, pattern in enumerate(patterns)
                if (pulse > 0) == (pattern > 0)
                and abs(pulse - pattern) <= max(abs(pattern) * 0.2, 80)
            ),
            None,
        )
        if pattern_index is None:
            if len(patterns) >= SIGNALDUINO_MAX_PATTERNS:
                return None
            pattern_index = len(patterns)
            patterns.append(pulse)
            counts.append(0)

        counts[pattern_index] += 1
        patterns[pattern_index] += (
            pulse - patterns[pattern_index]
        ) // counts[pattern_index]
        sequence.append(pattern_index)

    clock_candidates = [
        index
        for index, pattern in enumerate(patterns)
        if pattern > 0 and counts[index] > len(sequence) * 0.17
    ]
    if not clock_candidates:
        return None
    clock_index = min(clock_candidates, key=lambda index: patterns[index])
    clock = patterns[clock_index]

    sync_candidates = [
        index
        for index, pattern in enumerate(patterns)
        if pattern < 0
        and 6 <= abs(pattern) / clock <= 45
        and abs(pattern) <= 17_000
    ]
    sync_index = max(
        sync_candidates, key=lambda index: abs(patterns[index]), default=-1
    )

    pattern_fields = "".join(
        f"P{index}={pattern};" for index, pattern in enumerate(patterns)
    )
    pulse_data = "".join(str(index) for index in sequence)
    overflow_field = "O;" if overflow else ""
    return (
        f"MS;{pattern_fields}D={pulse_data};CP={clock_index:X};"
        f"SP={sync_index};{overflow_field}"
    )


def decode_protocol_ms(protocol_id: str, message: str) -> list[DecodedFrame]:
    """Decode a fixture through one registered protocol definition."""
    return decode_protocol_frames(PROTOCOL_REGISTRY[protocol_id], message)
