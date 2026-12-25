"""RF reception diagnostics and redacted config-entry diagnostics."""

from __future__ import annotations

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


_DIAGNOSTIC_REDACTIONS = {
    "address",
    "command",
    "raw_bits",
    "source_id",
    "name",
}


_DIAGNOSTIC_DEVICE_MAPS = {
    "approved_devices",
    "pending_devices",
}


def redact_diagnostics(value: Any, parent_key: str | None = None) -> Any:
    """Recursively redact identifiers and RF payload details."""
    if isinstance(value, dict):
        redacted: dict[Any, Any] = {}
        for index, (key, item) in enumerate(value.items()):
            output_key = f"**REDACTED_DEVICE_{index + 1}**" if parent_key in _DIAGNOSTIC_DEVICE_MAPS else key
            redacted[output_key] = (
                "**REDACTED**"
                if str(key) in _DIAGNOSTIC_REDACTIONS
                else redact_diagnostics(item, str(key))
            )
        return redacted
    if isinstance(value, (list, tuple)):
        return [redact_diagnostics(item) for item in value]
    return value


def config_entry_diagnostics(
    entry_data: dict[str, Any],
    options: dict[str, Any],
    runtime_diagnostics: dict[str, Any],
) -> dict[str, Any]:
    """Build the stable, redacted shape exposed by Home Assistant diagnostics."""
    return redact_diagnostics(
        {
            "config_entry": {
                "data": dict(entry_data),
                "options": dict(options),
            },
            "runtime": {
                "rf_diagnostics": dict(runtime_diagnostics),
            },
        }
    )


async def async_get_config_entry_diagnostics(hass, entry) -> dict[str, Any]:
    """Return redacted diagnostics for one SignalDuino gateway entry."""
    return config_entry_diagnostics(
        dict(entry.data),
        dict(entry.options),
        entry.runtime_data.rf_diagnostics,
    )
