"""Protocol-neutral parsing for SIGNALduino serial messages."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

try:
    from .models import MessageType, SignalDuinoMessage
except ImportError:  # pragma: no cover - direct unit-test imports
    from models import MessageType, SignalDuinoMessage

_PATTERN_FIELD = re.compile(r"P([0-9A-Fa-f])=(-?\d+)$")
_SUPPORTED_TYPES = {message_type.value for message_type in MessageType}


def parse_signalduino_message(raw: Any) -> SignalDuinoMessage | None:
    """Parse an MS, MU, or MC message while preserving unknown metadata."""
    if not isinstance(raw, str):
        return None
    fields = raw.rstrip(";").split(";")
    if not fields or fields[0] not in _SUPPORTED_TYPES:
        return None

    patterns: dict[int, int] = {}
    data = ""
    clock_pattern: int | None = None
    sync_pattern: int | None = None
    rssi: int | None = None

    try:
        for field in fields[1:]:
            if match := _PATTERN_FIELD.fullmatch(field):
                patterns[int(match.group(1), 16)] = int(match.group(2))
            elif field.startswith("D="):
                data = field[2:]
            elif field.startswith("CP="):
                clock_pattern = int(field.split("=", 1)[1], 16)
            elif field.startswith("SP="):
                sync_pattern = int(field[3:], 16)
            elif field.startswith("R="):
                rssi = int(field[2:], 10)
    except ValueError:
        return None

    return SignalDuinoMessage(
        message_type=MessageType(fields[0]),
        raw=raw,
        patterns=patterns,
        data=data,
        clock_pattern=clock_pattern,
        sync_pattern=sync_pattern,
        overflow="O" in fields[1:],
        rssi=rssi,
    )


def parse_ms_message(raw: Any) -> SignalDuinoMessage | None:
    """Parse an MS message, rejecting other SIGNALduino message types."""
    parsed = parse_signalduino_message(raw)
    return parsed if parsed is not None and parsed.message_type is MessageType.MS else None


def parse_signalduino_event(data: Any) -> SignalDuinoMessage | None:
    """Parse a SignalDuino ESPHome event and attach its gateway metadata."""
    if not isinstance(data, Mapping):
        return None

    parsed = parse_signalduino_message(data.get("message"))
    if parsed is None:
        return None

    declared_type = data.get("message_type")
    if declared_type is not None and declared_type != parsed.message_type.value:
        return None

    source_id = data.get("source_id")
    if source_id is not None and (not isinstance(source_id, str) or not source_id):
        return None

    frequency = data.get("gateway_frequency_hz")
    if frequency is None:
        gateway_frequency_hz = None
    elif isinstance(frequency, bool):
        return None
    else:
        try:
            gateway_frequency_hz = int(frequency)
        except (TypeError, ValueError):
            return None
        if gateway_frequency_hz <= 0:
            return None

    return replace(
        parsed,
        source_id=source_id,
        gateway_frequency_hz=gateway_frequency_hz,
    )
