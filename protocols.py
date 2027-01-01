"""Supported SIGNALduino protocol metadata and initial device approvals."""

# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from .learning import learning_is_active
from .protocol_hooks import (
    doorbell41_device_identity,
    freetec32_1_device_identity,
    itv1_device_identity,
)
from .protocol_model import PayloadEntitySpec, ProtocolSpec
from .weather0_1 import (
    decode_weather0_1_payload,
    weather0_1_device_identity,
    weather0_1_payload_metadata,
)
from .weather0_4 import (
    decode_weather0_4_payload,
    weather0_4_device_identity,
    weather0_4_payload_metadata,
)
from .weather_wh31 import (
    decode_protocol_125_capture,
    decode_weather_wh31_payload,
    weather_wh31_device_identity,
    weather_wh31_payload_metadata,
)
from .weather_wh25 import (
    decode_protocol_205_capture,
    decode_weather_wh25_payload,
    weather_wh25_device_identity,
    weather_wh25_payload_metadata,
)
from .weather_wh65 import (
    decode_protocol_204_capture,
    decode_weather_wh65_payload,
    weather_wh65_device_identity,
    weather_wh65_payload_metadata,
)

PROTOCOL_REGISTRY: dict[str, ProtocolSpec] = {
    "0": ProtocolSpec(
        id="0",
        name="Generic doorbell / unknown frame",
        encodings=("doorbell",),
        known_freqs_hz=(433_920_000,),
        development_status="fallback",
        recommended_roles=("bell", "button", "remote"),
        decoder_priority=1000,
    ),
    "0.1": ProtocolSpec(
        id="0.1",
        name="Auriol / Mebus weather sensor v2",
        comment="RFFHEM weather v2; trailing byte padding is handled by the payload adapter",
        encodings=("weather0.1",),
        known_freqs_hz=(433_920_000,),
        clockabs=None,
        clock_tolerance=0.4,
        zero=(1, -6),
        one=(1, -12),
        sync=(1, -26),
        length_min=24,
        length_max=32,
        development_status="experimental",
        enabled_by_default=True,
        recommended_roles=("weather",),
        decoder_priority=200,
        payload_decoder=decode_weather0_1_payload,
        payload_entities=(
            PayloadEntitySpec("temperature", "temperature"),
            PayloadEntitySpec("humidity", "humidity", optional=True),
            PayloadEntitySpec("battery", "battery_ok"),
        ),
        payload_metadata=weather0_1_payload_metadata,
        device_identity=weather0_1_device_identity,
    ),
    "0.4": ProtocolSpec(
        id="0.4",
        name="Auriol Z31092 weather sensor v5",
        encodings=("weather0.4",),
        known_freqs_hz=(433_920_000,),
        clockabs=450,
        clock_tolerance=0.4,
        zero=(1, -4),
        one=(1, -9),
        sync=(1, -20),
        length_min=32,
        length_max=36,
        development_status="experimental",
        recommended_roles=("weather",),
        decoder_priority=190,
        payload_decoder=decode_weather0_4_payload,
        payload_entities=(
            PayloadEntitySpec("temperature", "temperature"),
            PayloadEntitySpec("battery", "battery_ok"),
        ),
        payload_metadata=weather0_4_payload_metadata,
        device_identity=weather0_4_device_identity,
    ),
    "3": ProtocolSpec(
        id="3",
        name="ITv1 / EV1527 / PT2262",
        encodings=("ev1527", "pt2262"),
        known_freqs_hz=(433_920_000,),
        clockabs=None,
        clockpos=0,
        clock_tolerance=0.4,
        zero=(1, -3),
        one=(3, -1),
        sync=(1, -31),
        length_min=24,
        length_max=24,
        development_status="stable",
        enabled_by_default=True,
        decoder_priority=25,
        device_identity=itv1_device_identity,
        metadata={"deduplicate_frames": False},
    ),
    "32.1": ProtocolSpec(
        id="32.1",
        name="FreeTec PE-6946 doorbell",
        encodings=("doorbell32.1",),
        known_freqs_hz=(433_920_000,),
        clockabs=150,
        clock_tolerance=0.3,
        zero=(1, -4),
        one=(4, -2),
        sync=(1, -43),
        length_min=24,
        length_max=24,
        development_status="stable",
        enabled_by_default=True,
        recommended_roles=("bell",),
        decoder_priority=15,
        device_identity=freetec32_1_device_identity,
    ),
    "41": ProtocolSpec(
        id="41",
        name="Wireless doorbell (Elro / Kangtai / Unitec)",
        encodings=("doorbell41",),
        known_freqs_hz=(433_920_000,),
        clockabs=500,
        clock_tolerance=0.2,
        zero=(1, -3),
        one=(3, -1),
        sync=(1, -14),
        length_min=32,
        length_max=32,
        development_status="stable",
        enabled_by_default=True,
        recommended_roles=("bell",),
        decoder_priority=30,
        device_identity=doorbell41_device_identity,
        metadata={"reject_overflow": True},
    ),
    "125": ProtocolSpec(
        id="125",
        name="Fine Offset WH31 / DP50 FSK weather sensor",
        comment="Ralf9 protocol 125; CC1101 FIFO packets aligned after sync 0x2DD4",
        encodings=("weather125",),
        known_freqs_hz=(868_350_000,),
        length_min=56,
        length_max=56,
        development_status="stable",
        enabled_by_default=True,
        recommended_roles=("weather",),
        decoder_priority=50,
        capture_decoder=decode_protocol_125_capture,
        payload_decoder=decode_weather_wh31_payload,
        payload_entities=(
            PayloadEntitySpec("temperature", "temperature"),
            PayloadEntitySpec("humidity", "humidity"),
            PayloadEntitySpec("battery", "battery_ok"),
        ),
        payload_metadata=weather_wh31_payload_metadata,
        device_identity=weather_wh31_device_identity,
    ),
    "204": ProtocolSpec(
        id="204",
        name="Fine Offset WH24 / WH65A/B FSK weather station",
        comment="RFFHEM protocol 204; CC1101 FIFO packets aligned after sync 0x2DD4",
        encodings=("weather204",),
        known_freqs_hz=(868_350_000,),
        length_min=128,
        length_max=136,
        development_status="stable",
        enabled_by_default=True,
        recommended_roles=("weather",),
        decoder_priority=40,
        capture_decoder=decode_protocol_204_capture,
        payload_decoder=decode_weather_wh65_payload,
        payload_entities=(
            PayloadEntitySpec("temperature", "temperature"),
            PayloadEntitySpec("humidity", "humidity"),
            PayloadEntitySpec("battery", "battery_ok"),
            PayloadEntitySpec("wind_direction", "wind_direction"),
            PayloadEntitySpec("wind_speed", "wind_speed"),
            PayloadEntitySpec("gust_speed", "gust_speed"),
            PayloadEntitySpec("rainfall", "rainfall"),
            PayloadEntitySpec("uv_index", "uv_index"),
            PayloadEntitySpec("illuminance", "illuminance"),
        ),
        payload_metadata=weather_wh65_payload_metadata,
        device_identity=weather_wh65_device_identity,
    ),
    "205": ProtocolSpec(
        id="205",
        name="Fine Offset WH25 / WH25A / WH32B FSK weather sensor",
        comment="Ralf9 protocol 205; checksum mode with optional WH25A bitsum",
        encodings=("weather205",),
        known_freqs_hz=(868_300_000, 868_350_000),
        length_min=56,
        length_max=64,
        development_status="stable",
        enabled_by_default=True,
        recommended_roles=("weather",),
        decoder_priority=45,
        capture_decoder=decode_protocol_205_capture,
        payload_decoder=decode_weather_wh25_payload,
        payload_entities=(
            PayloadEntitySpec("temperature", "temperature"),
            PayloadEntitySpec("humidity", "humidity"),
            PayloadEntitySpec("pressure", "pressure"),
            PayloadEntitySpec("battery", "battery_ok"),
        ),
        payload_metadata=weather_wh25_payload_metadata,
        device_identity=weather_wh25_device_identity,
    ),
}
PROTOCOLS: dict[str, str] = {
    protocol_id: spec.name for protocol_id, spec in PROTOCOL_REGISTRY.items()
}
DEFAULT_PROTOCOL_IDS = tuple(
    protocol_id
    for protocol_id, spec in PROTOCOL_REGISTRY.items()
    if spec.enabled_by_default
)


LEARNING_DURATIONS: dict[int, str] = {
    30: "30 seconds",
    60: "1 minute",
    120: "2 minutes",
    300: "5 minutes",
}

DEVICE_ROLES: dict[str, str] = {
    "bell": "Doorbell",
    "button": "Button",
    "remote": "Remote control",
    "weather": "Weather sensor",
}

_PROTOCOLS_DE = {
    "0": "Generische Klingel / unbekannter Frame",
    "0.1": "Auriol-/Mebus-Wettersensor v2",
    "0.4": "Auriol Z31092 Wettersensor v5",
    "3": "ITv1 / EV1527 / PT2262",
    "32.1": "FreeTec PE-6946 Klingel",
    "41": "Funkklingel (Elro / Kangtai / Unitec)",
    "125": "Fine Offset WH31-/DP50-FSK-Wettersensor",
    "204": "Fine Offset WH24-/WH65-FSK-Wetterstation",
    "205": "Fine Offset WH25-/WH25A-/WH32B-FSK-Wettersensor",
}
_ROLES_DE = {
    "bell": "Türklingel",
    "button": "Taster",
    "remote": "Fernbedienung",
    "weather": "Wettersensor",
}
_DURATIONS_DE = {
    30: "30 Sekunden",
    60: "1 Minute",
    120: "2 Minuten",
    300: "5 Minuten",
}


def protocol_id_for_encoding(encoding: str) -> str:
    """Map a decoder's encoding label to its SIGNALduino protocol ID."""
    for protocol_id, spec in PROTOCOL_REGISTRY.items():
        if encoding in spec.encodings:
            return protocol_id
    return "0"


def protocol_spec_for_id(protocol_id: str) -> ProtocolSpec | None:
    """Return a registered protocol definition by ID."""
    return PROTOCOL_REGISTRY.get(protocol_id)


def decoder_specs(frequency_hz: int | None = None) -> tuple[ProtocolSpec, ...]:
    """Return compatible decoders in deterministic priority order."""
    return tuple(
        sorted(
            (
                spec
                for spec in PROTOCOL_REGISTRY.values()
                if frequency_hz is None or frequency_hz in spec.known_freqs_hz
            ),
            key=lambda spec: spec.decoder_priority,
        )
    )


def protocols_for_frequency(frequency_hz: int | None) -> tuple[str, ...]:
    """Return protocol IDs supported by a gateway frequency."""
    return tuple(spec.id for spec in decoder_specs(frequency_hz))


def protocol_ui_ids() -> tuple[str, ...]:
    """Return protocol IDs in stable registry/UI order."""
    return tuple(PROTOCOL_REGISTRY)


def format_frame_address(encoding: str, address: str) -> str:
    """Format EV1527 addresses as uppercase hexadecimal IDs."""
    if encoding == "ev1527":
        return f"{int(address, 2):05X}"
    return address


def protocol_name_for_id(protocol_id: str) -> str:
    """Return the user-facing name for a supported protocol ID."""
    return PROTOCOLS.get(protocol_id, f"Unknown protocol {protocol_id}")


def roles_for_encoding(encoding: str) -> dict[str, str]:
    """Return roles that make sense for a decoded frame encoding."""
    spec = protocol_spec_for_id(protocol_id_for_encoding(encoding))
    roles = spec.recommended_roles if spec is not None else ()
    return {role: DEVICE_ROLES[role] for role in roles if role in DEVICE_ROLES}


def localized_protocols(
    language: str, frequency_hz: int | None = None
) -> dict[str, str]:
    """Return frequency-compatible protocol labels for the active language."""
    labels = _PROTOCOLS_DE if language.startswith("de") else PROTOCOLS
    specs = (
        decoder_specs(frequency_hz)
        if frequency_hz is not None
        else tuple(PROTOCOL_REGISTRY.values())
    )
    return {
        protocol_id: labels.get(protocol_id, spec.name)
        for spec in specs
        if (protocol_id := spec.id)
    }


def default_protocol_ids_for_frequency(frequency_hz: int | None) -> tuple[str, ...]:
    """Return default protocol IDs supported by a gateway frequency."""
    compatible_ids = set(protocols_for_frequency(frequency_hz))
    return tuple(
        protocol_id
        for protocol_id in DEFAULT_PROTOCOL_IDS
        if protocol_id in compatible_ids
    )


def localized_duration_labels(language: str) -> dict[int, str]:
    """Return learning duration labels for the active language."""
    return _DURATIONS_DE if language.startswith("de") else LEARNING_DURATIONS


def localized_device_roles(language: str) -> dict[str, str]:
    """Return device role labels for the active language."""
    return _ROLES_DE if language.startswith("de") else DEVICE_ROLES