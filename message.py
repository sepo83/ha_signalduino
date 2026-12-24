"""Protocol-neutral parsing for SIGNALduino serial messages."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

try:
    from .errors import GatewayMetadataError, MessageParseError
    from .models import MessageType, SignalDuinoMessage
except ImportError:  # pragma: no cover - direct unit-test imports
    from errors import GatewayMetadataError, MessageParseError
    from models import MessageType, SignalDuinoMessage

_PATTERN_FIELD = re.compile(r"P([0-9A-Fa-f])=(-?\d+)$")
_SUPPORTED_TYPES = {message_type.value for message_type in MessageType}


def parse_signalduino_message(raw: Any) -> SignalDuinoMessage | None:
    """Parse an MS, MU, or MC message while preserving unknown metadata."""
    try:
        return parse_signalduino_message_strict(raw)
    except MessageParseError:
        return None


def parse_signalduino_message_strict(raw: Any) -> SignalDuinoMessage:
    """Parse a message or raise a typed format error."""
    if not isinstance(raw, str):
        raise MessageParseError("SignalDuino message must be a string")
    fields = raw.rstrip(";").split(";")
    if not fields or fields[0] not in _SUPPORTED_TYPES:
        raise MessageParseError("Unknown SignalDuino message type")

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
        raise MessageParseError("Invalid numeric SignalDuino field") from None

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
    try:
        return parse_signalduino_event_strict(data)
    except (MessageParseError, GatewayMetadataError):
        return None


def parse_signalduino_event_strict(data: Any) -> SignalDuinoMessage:
    """Parse an ESPHome event or raise a typed message/metadata error."""
    if not isinstance(data, Mapping):
        raise GatewayMetadataError("SignalDuino event data must be a mapping")

    parsed = parse_signalduino_message_strict(data.get("message"))

    declared_type = data.get("message_type")
    if declared_type is not None and declared_type != parsed.message_type.value:
        raise GatewayMetadataError("Declared message type does not match the payload")

    source_id = data.get("source_id")
    if source_id is not None and (not isinstance(source_id, str) or not source_id):
        raise GatewayMetadataError("Invalid source_id")

    frequency = data.get("gateway_frequency_hz")
    if frequency is None:
        gateway_frequency_hz = None
    elif isinstance(frequency, bool):
        raise GatewayMetadataError("Invalid gateway frequency")
    else:
        try:
            gateway_frequency_hz = int(frequency)
        except (TypeError, ValueError):
            raise GatewayMetadataError("Invalid gateway frequency") from None
        if gateway_frequency_hz <= 0:
            raise GatewayMetadataError("Gateway frequency must be positive")

    return replace(
        parsed,
        source_id=source_id,
        gateway_frequency_hz=gateway_frequency_hz,
    )
