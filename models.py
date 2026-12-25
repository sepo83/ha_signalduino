"""Typed data models for the SignalDuino integration."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class MessageType(StrEnum):
    """SignalDuino serial message categories."""

    MS = "MS"
    MU = "MU"
    MC = "MC"


@dataclass(frozen=True, slots=True)
class GatewayConfig:
    """Configuration and capabilities of one RF gateway."""

    source_id: str
    frequency_hz: int | None = None
    can_receive: bool = True
    can_transmit: bool = False

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> GatewayConfig:
        """Build normalized gateway capabilities from config-entry data."""
        frequency = data.get("gateway_frequency_hz")
        try:
            frequency_hz = int(frequency) if frequency is not None else None
        except (TypeError, ValueError):
            frequency_hz = None
        if frequency_hz is not None and frequency_hz <= 0:
            frequency_hz = None
        return cls(
            source_id=str(data.get("source_id", "")),
            frequency_hz=frequency_hz,
            can_receive=bool(data.get("gateway_can_receive", True)),
            can_transmit=bool(data.get("gateway_can_transmit", False)),
        )

    def as_dict(self) -> dict[str, Any]:
        """Return the persisted config-entry shape."""
        return {
            "source_id": self.source_id,
            "gateway_frequency_hz": self.frequency_hz,
            "gateway_can_receive": self.can_receive,
            "gateway_can_transmit": self.can_transmit,
        }


@dataclass(frozen=True, slots=True)
class SignalDuinoMessage:
    """Parsed protocol-neutral SignalDuino message."""

    message_type: MessageType
    raw: str
    source_id: str | None = None
    gateway_frequency_hz: int | None = None
    patterns: Mapping[int, int] = field(default_factory=dict)
    data: str = ""
    clock_pattern: int | None = None
    sync_pattern: int | None = None
    overflow: bool = False
    rssi: int | None = None


@dataclass(frozen=True, slots=True)
class DecodedFrame:
    """One protocol frame after decoding."""

    protocol_id: str
    encoding: str
    bits: str
    address: str
    command: str
    display_address: str | None = None

    @property
    def device_key(self) -> str:
        """Return the current canonical key for a sender."""
        return f"{self.encoding}_{self.address}"


@dataclass(frozen=True, slots=True)
class CandidateDevice:
    """One sender awaiting user approval."""

    protocol_id: str
    encoding: str
    address: str
    command: str
    raw_bits: str

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CandidateDevice:
        """Create a candidate from persisted options."""
        return cls(
            protocol_id=str(data.get("protocol_id", "0")),
            encoding=str(data.get("encoding", "unknown")),
            address=str(data.get("address", "")),
            command=str(data.get("command", "")),
            raw_bits=str(data.get("raw_bits", "")),
        )

    def as_dict(self) -> dict[str, Any]:
        """Return the current v1-compatible persisted candidate shape."""
        return {
            "protocol_id": self.protocol_id,
            "encoding": self.encoding,
            "address": self.address,
            "command": self.command,
            "raw_bits": self.raw_bits,
            "name": None,
            "role": None,
            "area_id": None,
        }


@dataclass(frozen=True, slots=True)
class ApprovedDevice(CandidateDevice):
    """One sender explicitly approved by the user."""

    name: str | None = None
    role: str | None = None
    area_id: str | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ApprovedDevice:
        """Create an approved device from persisted options."""
        return cls(
            protocol_id=str(data.get("protocol_id", "0")),
            encoding=str(data.get("encoding", "unknown")),
            address=str(data.get("address", "")),
            command=str(data.get("command", "")),
            raw_bits=str(data.get("raw_bits", "")),
            name=str(data["name"]) if data.get("name") is not None else None,
            role=str(data["role"]) if data.get("role") is not None else None,
            area_id=(
                str(data["area_id"]) if data.get("area_id") is not None else None
            ),
        )

    def as_dict(self) -> dict[str, Any]:
        """Return the current v1-compatible persisted device shape."""
        return {
            "protocol_id": self.protocol_id,
            "encoding": self.encoding,
            "address": self.address,
            "command": self.command,
            "raw_bits": self.raw_bits,
            "name": self.name,
            "role": self.role,
            "area_id": self.area_id,
        }


LearningListener = Callable[[], None]
DiagnosticsListener = Callable[[], None]
WeatherListener = Callable[[str, Any], None]
PayloadListener = WeatherListener


@dataclass(slots=True)
class SignalDuinoRuntimeData:
    """Typed runtime state for one configured gateway."""

    learning_until: float = 0.0
    learning_listeners: set[LearningListener] = field(default_factory=set)
    payload_listeners: set[PayloadListener] = field(default_factory=set)
    payload_readings: dict[str, Any] = field(default_factory=dict)
    reload_signature: tuple[Any, ...] = ()
    rf_diagnostic_listeners: set[DiagnosticsListener] = field(default_factory=set)
    rf_diagnostics: dict[str, Any] = field(
        default_factory=lambda: {"status": "idle"}
    )
    recent_receptions: dict[tuple[str, str, str], float] = field(
        default_factory=dict
    )

    def notify_learning_listeners(self) -> None:
        """Notify all entities affected by a learning-state change."""
        for listener in tuple(self.learning_listeners):
            listener()

    def notify_diagnostic_listeners(self) -> None:
        """Notify all RF diagnostic entities."""
        for listener in tuple(self.rf_diagnostic_listeners):
            listener()

    def publish_payload(self, device_key: str, payload: Any) -> None:
        """Store decoded payload data and notify subscribed entity consumers."""
        self.payload_readings[device_key] = payload
        for listener in tuple(self.payload_listeners):
            listener(device_key, payload)

    @property
    def weather_listeners(self) -> set[PayloadListener]:
        """Compatibility alias for payload listeners."""
        return self.payload_listeners

    @property
    def weather_readings(self) -> dict[str, Any]:
        """Compatibility alias for payload readings."""
        return self.payload_readings


@dataclass(frozen=True, slots=True)
class ReceptionDiagnostics:
    """Typed diagnostics for one RF reception result."""

    quality: int = 0
    status: str = "idle"
    last_error: str | None = None
    pulse_count: int = 0
    pattern_count: int = 0
    sync_found: bool = False
    overflow: bool = False
    quality_basis: str = "frame_structure"

    def as_dict(self) -> dict[str, int | bool | str | None]:
        """Return the legacy diagnostic dictionary exposed by entities."""
        return {
            "quality": self.quality,
            "status": self.status,
            "last_error": self.last_error,
            "pulse_count": self.pulse_count,
            "pattern_count": self.pattern_count,
            "sync_found": self.sync_found,
            "overflow": self.overflow,
            "quality_basis": self.quality_basis,
        }
