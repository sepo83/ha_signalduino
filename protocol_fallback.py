"""Optional protocol-zero fallback for unregistered RF patterns."""

from __future__ import annotations

try:
    from .message import parse_ms_message
    from .models import DecodedFrame
except ImportError:  # pragma: no cover - direct unit-test imports
    from message import parse_ms_message
    from models import DecodedFrame


def decode_doorbell_ms(message: str) -> list[DecodedFrame]:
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
    del sequence

    positive_patterns = [duration for duration in patterns.values() if duration > 0]
    negative_patterns = [duration for duration in patterns.values() if duration < 0]
    if not positive_patterns or not negative_patterns:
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
        DecodedFrame(
            protocol_id="0",
            encoding="doorbell",
            bits=data,
            address=f"doorbell_{rounded_clock}_{rounded_sync}_{address_prefix}",
            command=data,
        )
    ]
