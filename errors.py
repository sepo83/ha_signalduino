"""Typed errors for HA SignalDuino message and gateway processing."""


class SignalDuinoError(Exception):
    """Base class for expected HA SignalDuino processing failures."""

    code = "signalduino_error"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        if code is not None:
            self.code = code


class MessageParseError(SignalDuinoError):
    """The raw SIGNALduino message cannot be parsed."""

    code = "invalid_message"


class UnsupportedMessageTypeError(SignalDuinoError):
    """A valid SIGNALduino message uses an unsupported message type."""

    code = "unsupported_message_type"


class GatewayMetadataError(SignalDuinoError):
    """Gateway event metadata is missing, malformed, or inconsistent."""

    code = "invalid_gateway_metadata"


class UnsupportedContractVersionError(SignalDuinoError):
    """The ESPHome event contract is outside the supported version range."""

    code = "unsupported_contract_version"


class UnsupportedComponentVersionError(SignalDuinoError):
    """The ESPHome signalduino_ms serializer is unsupported."""

    code = "unsupported_component_version"

    def __init__(self, version: int) -> None:
        self.version = version
        super().__init__(f"Unsupported signalduino_ms component version: {version}")
