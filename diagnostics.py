"""Pure helpers for RF reception diagnostics."""

from typing import Any

try:
    from .models import ReceptionDiagnostics
    from .message import parse_ms_message
except ImportError:  # pragma: no cover - direct unit-test imports
    from models import ReceptionDiagnostics
    from message import parse_ms_message


def ms_diagnostics(message: Any) -> dict[str, int | bool | str | None]:
    """Extract basic quality indicators from a SignalDuino MS message."""
    return reception_diagnostics(message).as_dict()


def reception_diagnostics(message: Any) -> ReceptionDiagnostics:
    """Build typed basic quality indicators from an MS message."""
    if not isinstance(message, str) or not message.startswith("MS;"):
        return ReceptionDiagnostics(
            status="malformed",
            last_error="invalid_message",
        )

    parsed = parse_ms_message(message)
    if parsed is None:
        return ReceptionDiagnostics(
            status="malformed",
            last_error="invalid_message",
        )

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

    return ReceptionDiagnostics(
        quality=quality,
        status="ok" if sync_found else "decode_failed",
        last_error=None if sync_found else "sync_not_found",
        pulse_count=pulse_count,
        pattern_count=pattern_count,
        sync_found=sync_found,
        overflow=overflow,
    )
