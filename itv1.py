"""Demodulation helpers for SIGNALduino ITv1 protocol 3."""

from collections.abc import Sequence
from dataclasses import dataclass
import re
from time import monotonic

ITV1_FRAME_BITS = 24
SIGNALDUINO_MAX_PATTERNS = 10
SIGNALDUINO_MAX_PULSES = 254
_TRISTATE = {"00": "0", "11": "1", "01": "F"}
_PATTERN_FIELD = re.compile(r"P([0-9A-F])=(-?\d+)$")


@dataclass(frozen=True)
class IntertechnoFrame:
    """One demodulated ITv1/PT2262- or EV1527-compatible frame."""

    bits: str
    encoding: str
    address: str
    command: str

    @property
    def device_key(self) -> str:
        """Return the stable part used to identify a sender."""
        return f"{self.encoding}_{self.address}"


class FrameConfirmer:
    """Require repeated identical frames before accepting an unknown sender."""

    def __init__(
        self,
        required_frames: int = 2,
        window_seconds: float = 2.0,
    ) -> None:
        self._required_frames = required_frames
        self._window_seconds = window_seconds
        self._pending: dict[str, tuple[int, float]] = {}

    def observe(self, frame: IntertechnoFrame, now: float | None = None) -> bool:
        """Return true once the same complete frame is seen enough times."""
        observed_at = monotonic() if now is None else now
        self._pending = {
            bits: pending
            for bits, pending in self._pending.items()
            if observed_at - pending[1] <= self._window_seconds
        }

        previous = self._pending.get(frame.device_key)
        if previous is None:
            self._pending[frame.device_key] = (1, observed_at)
            return False

        count = previous[0] + 1
        if count >= self._required_frames:
            del self._pending[frame.device_key]
            return True

        self._pending[frame.device_key] = (count, observed_at)
        return False


def _near_units(duration: int, units: float, clock: float) -> bool:
    expected = units * clock
    return abs(duration - expected) <= max(expected * 0.4, clock * 0.45)


def timings_to_ms(timings: Sequence[int]) -> str | None:
    """Format signed raw timings as a compact SignalDuino MS message."""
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
        patterns[pattern_index] += (pulse - patterns[pattern_index]) // counts[pattern_index]
        sequence.append(pattern_index)

    min_clock_count = len(sequence) * 0.17
    clock_candidates = [
        index
        for index, pattern in enumerate(patterns)
        if pattern > 0 and counts[index] > min_clock_count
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
    if not sync_candidates:
        return None
    sync_index = max(sync_candidates, key=lambda index: abs(patterns[index]))

    pattern_fields = "".join(
        f"P{index}={pattern};" for index, pattern in enumerate(patterns)
    )
    pulse_data = "".join(str(index) for index in sequence)
    overflow_field = "O;" if overflow else ""
    return (
        f"MS;{pattern_fields}D={pulse_data};CP={clock_index:X};"
        f"SP={sync_index:X};{overflow_field}"
    )


def _make_frame(bits: str) -> IntertechnoFrame:
    trits = [_TRISTATE.get(bits[index : index + 2]) for index in range(0, len(bits), 2)]
    if all(trit is not None for trit in trits):
        trit_values = [trit for trit in trits if trit is not None]
        return IntertechnoFrame(
            bits=bits,
            encoding="pt2262",
            address="".join(trit_values[:8]),
            command="".join(trit_values[8:]),
        )

    return IntertechnoFrame(
        bits=bits,
        encoding="ev1527",
        address=bits[:20],
        command=bits[20:],
    )


def decode_itv1_ms(message: str) -> list[IntertechnoFrame]:
    """Decode ITv1 frames from a SignalDuino MS message."""
    if not message.startswith("MS;"):
        return []

    patterns: dict[int, int] = {}
    data: str | None = None
    clock_index: int | None = None
    sync_index: int | None = None

    for field in message.rstrip(";").split(";")[1:]:
        if field == "O":
            return []
        if match := _PATTERN_FIELD.fullmatch(field):
            patterns[int(match.group(1), 16)] = int(match.group(2))
        elif field.startswith("D="):
            data = field[2:]
        elif field.startswith("CP="):
            try:
                clock_index = int(field[3:], 16)
            except ValueError:
                return []
        elif field.startswith("SP="):
            try:
                sync_index = int(field[3:], 16)
            except ValueError:
                return []

    if data is None or clock_index not in patterns or sync_index not in patterns:
        return []
    clock = patterns[clock_index]
    sync = patterns[sync_index]
    if clock <= 0 or sync >= 0:
        return []

    try:
        sequence = [int(char, 16) for char in data]
    except ValueError:
        return []

    frames: list[IntertechnoFrame] = []
    bits: list[str] = []
    index = 0

    while index + 1 < len(sequence):
        mark_index = sequence[index]
        space_index = sequence[index + 1]
        if mark_index not in patterns or space_index not in patterns:
            index += 1
            continue

        mark = patterns[mark_index]
        space = patterns[space_index]
        if mark <= 0 or space >= 0:
            index += 1
            continue

        positive = float(mark)
        negative = float(-space)

        if mark_index == clock_index and space_index == sync_index:
            if len(bits) == ITV1_FRAME_BITS:
                frames.append(_make_frame("".join(bits)))
            bits.clear()
            index += 2
            continue

        if _near_units(positive, 3, clock) and _near_units(negative, 1, clock):
            bits.append("1")
            index += 2
        elif _near_units(positive, 1, clock) and _near_units(negative, 3, clock):
            bits.append("0")
            index += 2
        else:
            if len(bits) == ITV1_FRAME_BITS:
                frames.append(_make_frame("".join(bits)))
            bits.clear()
            index += 1

        if len(bits) > ITV1_FRAME_BITS:
            bits.clear()

    if len(bits) == ITV1_FRAME_BITS:
        frames.append(_make_frame("".join(bits)))

    return frames


def decode_itv1(timings: Sequence[int]) -> list[IntertechnoFrame]:
    """Format raw timings as MS, then decode ITv1 frames from that message."""
    message = timings_to_ms(timings)
    return decode_itv1_ms(message) if message is not None else []


def decode_doorbell_ms(message: str) -> list[IntertechnoFrame]:
    """Recognize a generic 200-700 us two-state wireless-doorbell MS frame."""
    if not message.startswith("MS;"):
        return []

    patterns: dict[int, int] = {}
    data: str | None = None
    clock_index: int | None = None
    sync_index: int | None = None

    for field in message.rstrip(";").split(";")[1:]:
        if field == "O":
            return []
        if match := _PATTERN_FIELD.fullmatch(field):
            patterns[int(match.group(1), 16)] = int(match.group(2))
        elif field.startswith("D="):
            data = field[2:]
        elif field.startswith("CP="):
            try:
                clock_index = int(field[3:], 16)
            except ValueError:
                return []
        elif field.startswith("SP="):
            try:
                sync_index = int(field[3:], 16)
            except ValueError:
                return []

    if data is None or len(data) < 24:
        return []
    if clock_index not in patterns or sync_index not in patterns:
        return []

    clock = patterns[clock_index]
    sync = patterns[sync_index]
    if not 200 <= clock <= 700:
        return []
    if sync >= -7000:
        return []

    rounded_clock = ((clock + 50) // 100) * 100
    rounded_sync = (((-sync) + 500) // 1000) * 1000

    return [
        IntertechnoFrame(
            bits=data,
            encoding="doorbell",
            address=f"doorbell_{rounded_clock}_{rounded_sync}",
            command=data,
        )
    ]


def decode_doorbell41_ms(message: str) -> list[IntertechnoFrame]:
    """Decode RFFHEM protocol ID 41: 500us clock, Elro/Unitec two-state doorbell."""
    if not message.startswith("MS;"):
        return []

    patterns: dict[int, int] = {}
    data: str | None = None
    clock_index: int | None = None
    sync_index: int | None = None

    for field in message.rstrip(";").split(";")[1:]:
        if field == "O":
            return []
        if match := _PATTERN_FIELD.fullmatch(field):
            patterns[int(match.group(1), 16)] = int(match.group(2))
        elif field.startswith("D="):
            data = field[2:]
        elif field.startswith("CP="):
            try:
                clock_index = int(field[3:], 16)
            except ValueError:
                return []
        elif field.startswith("SP="):
            try:
                sync_index = int(field[3:], 16)
            except ValueError:
                return []

    if data is None or clock_index not in patterns or sync_index not in patterns:
        return []

    clock = patterns[clock_index]
    sync = patterns[sync_index]
    if not 400 <= clock <= 600 or not 6000 <= abs(sync) <= 8000:
        return []

    try:
        sequence = [int(char, 16) for char in data]
    except ValueError:
        return []

    bits: list[str] = []
    for index in range(0, len(sequence) - 1, 2):
        mark_index = sequence[index]
        space_index = sequence[index + 1]
        if mark_index not in patterns or space_index not in patterns:
            continue

        mark = patterns[mark_index]
        space = patterns[space_index]
        if mark <= 0 or space >= 0:
            continue

        if _near_units(mark, 1, clock) and _near_units(-space, 3, clock):
            bits.append("0")
        elif _near_units(mark, 3, clock) and _near_units(-space, 1, clock):
            bits.append("1")

    if len(bits) < 32:
        return []

    code = "".join(bits[:32])
    return [
        IntertechnoFrame(
            bits=code,
            encoding="doorbell41",
            address=f"P41#{code[:16]}",
            command=code[16:32],
        )
    ]