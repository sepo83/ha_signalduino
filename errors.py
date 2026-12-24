"""Typed errors for SignalDuino message and gateway processing."""


class SignalDuinoError(Exception):
    """Base class for expected SignalDuino processing failures."""

    code = "signalduino_error"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        if code is not None:
            self.code = code


class MessageParseError(SignalDuinoError):
    """The raw SignalDuino message cannot be parsed."""

    code = "invalid_message"


class UnsupportedMessageTypeError(SignalDuinoError):
    """A valid SignalDuino message uses an unsupported message type."""

    code = "unsupported_message_type"


class GatewayMetadataError(SignalDuinoError):
    """Gateway event metadata is missing, malformed, or inconsistent."""

    code = "invalid_gateway_metadata"
