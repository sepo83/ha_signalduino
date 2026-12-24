"""Pure helpers for RF reception diagnostics."""

from typing import Any

try:
    from .message import parse_ms_message
except ImportError:  # pragma: no cover - direct unit-test imports
    from message import parse_ms_message


def ms_diagnostics(message: Any) -> dict[str, int | bool | str | None]:
    """Extract basic quality indicators from a SignalDuino MS message."""
    if not isinstance(message, str) or not message.startswith("MS;"):
        return {
            "quality": 0,
            "status": "malformed",
            "last_error": "invalid_message",
            "pulse_count": 0,
            "pattern_count": 0,
            "sync_found": False,
            "overflow": False,
            "quality_basis": "frame_structure",
        }

    parsed = parse_ms_message(message)
    if parsed is None:
        return {
            "quality": 0,
            "status": "malformed",
            "last_error": "invalid_message",
            "pulse_count": 0,
            "pattern_count": 0,
            "sync_found": False,
            "overflow": False,
            "quality_basis": "frame_structure",
        }

    sync_found = parsed.sync_pattern is not None and parsed.sync_pattern >= 0
    overflow = parsed.overflow
    pulse_count = len(parsed.data)
    pattern_count = len(parsed.patterns)
    quality = 30
    if sync_found:
        quality += 40
    if pattern_count >= 2:
        quality += 15
    if pulse_count >= 40:
        quality += 15
    if overflow:
        quality = max(0, quality - 15)

    return {
        "quality": quality,
        "status": "ok" if sync_found else "decode_failed",
        "last_error": None if sync_found else "sync_not_found",
        "pulse_count": pulse_count,
        "pattern_count": pattern_count,
        "sync_found": sync_found,
        "overflow": overflow,
        "quality_basis": "frame_structure",
    }
