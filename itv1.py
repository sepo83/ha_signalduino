"""Demodulation helpers for SIGNALduino ITv1 protocol 3."""

from collections.abc import Sequence
from dataclasses import dataclass
from time import monotonic

try:
    from .message import parse_ms_message
except ImportError:  # pragma: no cover - direct unit-test imports
    from message import parse_ms_message

ITV1_FRAME_BITS = 24
DOORBELL32_1_FRAME_BITS = 24
WEATHER0_4_MIN_BITS = 32
WEATHER0_4_MAX_BITS = 36
SIGNALDUINO_MAX_PATTERNS = 8
SIGNALDUINO_MAX_PULSES = 254
_TRISTATE = {"00": "0", "11": "1", "01": "F"}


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


@dataclass(frozen=True)
class Weather0_1Reading:
    """Values decoded from a Mebus/Auriol-style protocol 0.1 payload."""

    sensor_id: int
    channel: int
    temperature: float
    humidity: int | None
    battery_ok: bool
    manual_mode: bool


@dataclass(frozen=True)
class Weather0_4Reading:
    """Values decoded by CUL_TCM97001 from an Auriol 0.4 payload."""

    sensor_id: int
    temperature: float
    battery_ok: bool
    manual_mode: bool
    trend: str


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


def itv1_device_identity(spec, message, bits: str):
    """Build an explicit decoded frame and stable sender identity for protocol 3."""
    try:
        from .models import DecodedFrame
    except ImportError:  # pragma: no cover - direct unit-test imports
        from models import DecodedFrame

    frame = _make_frame(bits)
    return DecodedFrame(
        protocol_id=spec.id,
        encoding=frame.encoding,
        bits=frame.bits,
        address=frame.address,
        command=frame.command,
    )


def decode_itv1_ms(message: str) -> list[IntertechnoFrame]:
    """Decode ITv1 frames from a SignalDuino MS message."""
    try:
        from .protocol_engine import decode_protocol_frames
        from .protocols import PROTOCOL_REGISTRY
    except ImportError:  # pragma: no cover - direct unit-test imports
        from protocol_engine import decode_protocol_frames
        from protocols import PROTOCOL_REGISTRY

    return [
        IntertechnoFrame(
            bits=frame.bits,
            encoding=frame.encoding,
            address=frame.address,
            command=frame.command,
        )
        for frame in decode_protocol_frames(PROTOCOL_REGISTRY["3"], message)
    ]


def decode_itv1(timings: Sequence[int]) -> list[IntertechnoFrame]:
    """Format raw timings as MS, then decode ITv1 frames from that message."""
    message = timings_to_ms(timings)
    return decode_itv1_ms(message) if message is not None else []


def decode_doorbell_ms(message: str) -> list[IntertechnoFrame]:
    """Recognize a generic wireless-doorbell MS frame, with or without SP."""
    parsed = parse_ms_message(message)
    if parsed is None:
        return []

    patterns = dict(parsed.patterns)
    data = parsed.data
    clock_index = parsed.clock_pattern
    sync_index = parsed.sync_pattern

    if len(data) < 24:
        return []

    try:
        sequence = [int(char, 16) for char in data]
    except ValueError:
        return []

    positive_patterns = [duration for duration in patterns.values() if duration > 0]
    negative_patterns = [duration for duration in patterns.values() if duration < 0]
    if not positive_patterns or len(negative_patterns) < 1:
        return []

    if clock_index is not None and clock_index in patterns:
        clock = patterns[clock_index]
    else:
        clock = min(positive_patterns)

    valid_sync = (
        sync_index is not None
        and sync_index in patterns
        and patterns[sync_index] < -7000
    )
    if valid_sync:
        sync = patterns[sync_index]
        rounded_sync = (((-sync) + 500) // 1000) * 1000
    else:
        rounded_sync = 0

    rounded_clock = ((clock + 50) // 100) * 100

    address_prefix = data[:12]
    stable_probe = data[:24]
    for period in range(6, min(24, len(stable_probe)) + 1):
        candidate = stable_probe[:period]
        if (candidate * ((24 + period - 1) // period))[:24] == stable_probe:
            address_prefix = candidate
            break

    return [
        IntertechnoFrame(
            bits=data,
            encoding="doorbell",
            address=f"doorbell_{rounded_clock}_{rounded_sync}_{address_prefix}",
            command=data,
        )
    ]


def decode_doorbell41_ms(message: str) -> list[IntertechnoFrame]:
    """Decode RFFHEM protocol 41 through the declarative engine."""
    try:
        from .protocol_engine import decode_protocol_frames
        from .protocols import PROTOCOL_REGISTRY
    except ImportError:  # pragma: no cover - direct unit-test imports
        from protocol_engine import decode_protocol_frames
        from protocols import PROTOCOL_REGISTRY

    return [
        IntertechnoFrame(
            bits=frame.bits,
            encoding=frame.encoding,
            address=frame.address,
            command=frame.command,
        )
        for frame in decode_protocol_frames(PROTOCOL_REGISTRY["41"], message)
    ]


def doorbell41_device_identity(spec, message, bits: str):
    """Build stable protocol-41 address and command fields."""
    try:
        from .models import DecodedFrame
    except ImportError:  # pragma: no cover - direct unit-test imports
        from models import DecodedFrame

    return DecodedFrame(
        protocol_id=spec.id,
        encoding="doorbell41",
        bits=bits,
        address=f"P41#{bits[:16]}",
        command=bits[16:32],
    )


def decode_freetec32_1_ms(message: str) -> list[IntertechnoFrame]:
    """Decode RFFHEM protocol 32.1 through the declarative engine."""
    try:
        from .protocol_engine import decode_protocol_frames
        from .protocols import PROTOCOL_REGISTRY
    except ImportError:  # pragma: no cover - direct unit-test imports
        from protocol_engine import decode_protocol_frames
        from protocols import PROTOCOL_REGISTRY

    return [
        IntertechnoFrame(
            bits=frame.bits,
            encoding=frame.encoding,
            address=frame.address,
            command=frame.command,
        )
        for frame in decode_protocol_frames(PROTOCOL_REGISTRY["32.1"], message)
    ]


def freetec32_1_device_identity(spec, message, bits: str):
    """Build the stable P32 device address after generic demodulation."""
    try:
        from .models import DecodedFrame
    except ImportError:  # pragma: no cover - direct unit-test imports
        from models import DecodedFrame

    code = int(bits, 2)
    return DecodedFrame(
        protocol_id=spec.id,
        encoding="doorbell32.1",
        bits=bits,
        address=f"P32#{code:06X}",
        command=bits,
    )


def decode_weather0_4_ms(message: str) -> list[IntertechnoFrame]:
    """Compatibility wrapper for the declarative protocol 0.4 decoder."""
    try:
        from .weather0_4 import decode_weather0_4_ms as decode
    except ImportError:  # pragma: no cover - direct unit-test imports
        from weather0_4 import decode_weather0_4_ms as decode
    return decode(message)


def decode_weather0_1_ms(message: str) -> list[IntertechnoFrame]:
    """Compatibility wrapper for the declarative protocol 0.1 decoder."""
    try:
        from .weather0_1 import decode_weather0_1_ms as decode
    except ImportError:  # pragma: no cover - direct unit-test imports
        from weather0_1 import decode_weather0_1_ms as decode
    return decode(message)


def decode_weather0_1_payload(bits: str) -> Weather0_1Reading | None:
    """Decode a Mebus/Auriol-style protocol 0.1 payload."""
    if not 24 <= len(bits) <= 32 or any(bit not in "01" for bit in bits):
        return None

    padded = bits.ljust(32, "0")
    sensor_id = int(padded[:8], 2)
    battery_ok = bool(int(padded[8]))
    channel = int(padded[10:12], 2) + 1
    raw_temperature = int(padded[12:24], 2)
    if raw_temperature & 0x800:
        raw_temperature -= 0x1000
    temperature = raw_temperature / 10
    if not -50 <= temperature <= 80:
        return None

    humidity = int(padded[24:32], 2) if len(bits) >= 32 else None
    if humidity is not None and humidity > 110:
        return None

    return Weather0_1Reading(
        sensor_id=sensor_id,
        channel=channel,
        temperature=temperature,
        humidity=humidity,
        battery_ok=battery_ok,
        manual_mode=bool(int(padded[9])),
    )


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