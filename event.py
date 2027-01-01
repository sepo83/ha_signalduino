"""Event entities for decoded HA SignalDuino frames."""

from __future__ import annotations

from collections.abc import Callable
import logging
from time import monotonic

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_APPROVED_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    CONF_SOURCE_ID,
    CONF_GATEWAY_FREQUENCY_HZ,
    ESPHOME_MS_EVENT,
)
from .models import DecodedFrame, GatewayConfig
from .errors import (
    SignalDuinoError,
    UnsupportedComponentVersionError,
    UnsupportedContractVersionError,
    UnsupportedMessageTypeError,
)
from .receiver import (
    dispatch_approved_frame,
    frame_has_payload_decoder,
    receive_signalduino_event,
)
from .notifications import notify_candidate
from .diagnostics import reception_diagnostics_dict
from .learning import learning_is_active, process_decoded_frame
from .protocols import format_frame_address
from .device_options import approved_device_frame
from .entities.events import GatewayActivityEvent, IntertechnoButtonEvent
from .entities.device_info import link_gateway_to_esphome_device

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0


def _display_address(frame: DecodedFrame) -> str:
    return format_frame_address(frame.encoding, frame.address)


def _record_rf_diagnostics(hass: HomeAssistant, entry: ConfigEntry, **changes) -> None:
    """Store the latest RF burst metrics and notify diagnostic entities."""
    runtime = entry.runtime_data
    runtime.rf_diagnostics.update(changes)
    runtime.notify_diagnostic_listeners()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Subscribe to ESPHome MS events and process approved or pending sender devices."""
    async_add_entities([GatewayActivityEvent(entry)])
    if not GatewayConfig.from_dict(entry.data).can_receive:
        return

    entities: dict[str, IntertechnoButtonEvent] = {}
    approved = dict(entry.options.get(CONF_APPROVED_DEVICES, {}))
    initial_entities: list[EventEntity] = []
    for device_key, device in approved.items():
        frame = approved_device_frame(device)
        if frame_has_payload_decoder(frame):
            continue

        entity = IntertechnoButtonEvent(entry, frame, device)
        entities[device_key] = entity
        initial_entities.append(entity)
    if initial_entities:
        async_add_entities(initial_entities)

    @callback
    def handle_signal(event: Event) -> None:
        event_data = event.data
        message = event_data.get("message")
        try:
            reception = receive_signalduino_event(
                event_data,
                entry.data[CONF_SOURCE_ID],
                entry.runtime_data.recent_receptions,
                monotonic(),
                entry.data.get(CONF_GATEWAY_FREQUENCY_HZ),
            )
        except (
            UnsupportedContractVersionError,
            UnsupportedComponentVersionError,
        ) as err:
            _LOGGER.warning(
                "Ignoring incompatible HA SignalDuino firmware contract (%s)", err.code
            )
            _record_rf_diagnostics(
                hass,
                entry,
                status="contract_incompatible",
                last_error=err.code,
                contract_version=event_data.get("signalduino_contract_version"),
                contract_status="unsupported",
                component_version=(
                    err.version
                    if isinstance(err, UnsupportedComponentVersionError)
                    else None
                ),
            )
            return
        except UnsupportedMessageTypeError as err:
            _LOGGER.debug(
                "Ignoring unsupported HA SignalDuino event type (%s)", err.code
            )
            return
        except SignalDuinoError as err:
            _LOGGER.debug(
                "Ignoring malformed HA SignalDuino event payload (%s)", err.code
            )
            diagnostics = reception_diagnostics_dict(message)
            diagnostics["last_error"] = err.code
            _record_rf_diagnostics(hass, entry, **diagnostics)
            return
        if reception is None:
            return
        link_gateway_to_esphome_device(
            hass,
            entry.entry_id,
            entry.data[CONF_SOURCE_ID],
            event_data.get("device_id"),
        )
        _record_rf_diagnostics(
            hass,
            entry,
            contract_version=(
                reception.message.contract_version
                if reception.message.contract_version is not None
                else "legacy"
            ),
            contract_status=(
                "supported"
                if reception.message.contract_version is not None
                else "legacy_compatible"
            ),
            component_version=reception.message.component_version,
        )
        if reception.frequency_mismatch:
            _record_rf_diagnostics(
                hass,
                entry,
                frequency_mismatch=True,
                last_error="gateway_frequency_mismatch",
            )
        if reception.duplicate:
            _LOGGER.debug(
                "Ignoring duplicate HA SignalDuino reception (%s)",
                reception.message.message_type.value,
            )
            return

        message = reception.message.raw
        frames = reception.frames
        if not frames:
            _LOGGER.debug(
                "HA SignalDuino %s frame not decoded",
                reception.message.message_type.value,
            )
            diagnostics = reception_diagnostics_dict(message)
            diagnostics["status"] = "decode_failed"
            diagnostics["last_error"] = "unsupported_frame"
            _record_rf_diagnostics(hass, entry, **diagnostics)
            return

        options = entry.options
        whitelist = set(options.get(CONF_PROTOCOL_WHITELIST, []))
        now = monotonic()
        learning_active = learning_is_active(entry.runtime_data, now)

        for frame in frames:
            protocol_id = frame.protocol_id
            if protocol_id not in whitelist:
                _record_rf_diagnostics(
                    hass,
                    entry,
                    **{
                        **reception_diagnostics_dict(message),
                        "status": "protocol_disabled",
                        "last_error": f"protocol_{protocol_id}",
                        "last_protocol": protocol_id,
                    },
                )
                log = _LOGGER.warning if learning_active else _LOGGER.debug
                log(
                    "Ignoring decoded protocol %s frame during %s: protocol is not enabled",
                    protocol_id,
                    "learning" if learning_active else "normal operation",
                )
                continue

            decision = process_decoded_frame(
                frame, options, entry.runtime_data, now
            )
            if decision.disposition == "ignored":
                continue

            matched_device_key = decision.matched_device_key
            if decision.disposition == "candidate":
                assert decision.updated_options is not None
                hass.config_entries.async_update_entry(
                    entry, options=decision.updated_options
                )
                options = decision.updated_options
                if decision.is_new_candidate:
                    notify_candidate(
                        hass,
                        entry.entry_id,
                        frame.device_key,
                        protocol_id,
                        _display_address(frame),
                        frame.encoding,
                        frame.command,
                    )
                _record_rf_diagnostics(
                    hass,
                    entry,
                    **{
                        **reception_diagnostics_dict(message),
                        "status": "candidate",
                        "last_protocol": protocol_id,
                        "last_address": _display_address(frame),
                    },
                )
                continue

            _record_rf_diagnostics(
                hass,
                entry,
                **{
                    **reception_diagnostics_dict(message),
                    "status": "ok",
                    "last_error": None,
                    "last_protocol": protocol_id,
                    "last_address": _display_address(frame),
                },
            )

            update_key = matched_device_key or frame.device_key
            destination = dispatch_approved_frame(
                frame, update_key, entry.runtime_data
            )
            if destination == "payload":
                continue
            if destination == "payload_invalid":
                _LOGGER.warning(
                    "Approved protocol %s payload could not be decoded", protocol_id
                )
                _record_rf_diagnostics(
                    hass,
                    entry,
                    **{
                        **reception_diagnostics_dict(message),
                        "status": "payload_decode_failed",
                        "last_error": "payload_decode_failed",
                        "last_protocol": protocol_id,
                    },
                )
                continue

            entity = entities.get(matched_device_key)
            if entity is None:
                _LOGGER.warning(
                    "No event entity is available for approved sender %s",
                    matched_device_key,
                )
                continue
            entity.publish_frame(frame)

    unsubscribe: Callable[[], None] = hass.bus.async_listen(
        ESPHOME_MS_EVENT, handle_signal
    )
    entry.async_on_unload(unsubscribe)