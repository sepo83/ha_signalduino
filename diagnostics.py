"""Pure helpers for RF reception diagnostics."""

from typing import Any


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

    fields = message.rstrip(";").split(";")
    patterns = {field for field in fields if field.startswith("P") and "=" in field}
    data = next((field[2:] for field in fields if field.startswith("D=")), "")
    sync = next((field[3:] for field in fields if field.startswith("SP=")), "")
    sync_found = False
    try:
        sync_found = int(sync, 10) >= 0
    except (TypeError, ValueError):
        pass
    overflow = "O" in fields
    pulse_count = len(data)
    pattern_count = len(patterns)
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
