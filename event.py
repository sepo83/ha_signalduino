"""Event entities for decoded SignalDuino frames."""

from __future__ import annotations

from collections.abc import Callable
import logging
from time import monotonic

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_APPROVED_DEVICES,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    CONF_SOURCE_ID,
    DOMAIN,
    ESPHOME_MS_EVENT,
    EVENT_TYPE_BUTTON_PRESSED,
    REPEAT_WINDOW_SECONDS,
)
from .itv1 import (
    IntertechnoFrame,
    decode_doorbell_ms,
    decode_itv1_ms,
    decode_doorbell41_ms,
    decode_freetec32_1_ms,
)
from .weather0_1 import decode_weather0_1_ms
from .weather0_4 import decode_weather0_4_ms
from .itv1 import (
    decode_weather0_1_payload,
    decode_weather0_4_payload,
)
from .errors import SignalDuinoError
from .message import parse_signalduino_event_strict
from .notifications import ACTIVITY_EVENT, notify_candidate
from .diagnostics import ms_diagnostics
from .protocols import (
    format_frame_address,
    learning_is_active,
    protocol_id_for_encoding,
    protocol_name_for_id,
)
from .device_options import (
    gateway_device_identifier,
    matching_approved_device_key,
)

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0


def _display_address(frame: IntertechnoFrame) -> str:
    return format_frame_address(frame.encoding, frame.address)


def _matching_device_key(
    frame: IntertechnoFrame, devices: dict[str, dict]
) -> str | None:
    """Find a device by canonical key or legacy weather sensor identity."""
    return matching_approved_device_key(
        devices, frame.device_key, frame.encoding, frame.bits
    )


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
    entities: dict[str, IntertechnoButtonEvent] = {}
    approved = dict(entry.options.get(CONF_APPROVED_DEVICES, {}))
    initial_entities: list[EventEntity] = [GatewayActivityEvent(entry)]
    for device_key, device in approved.items():
        encoding = str(device.get("encoding") or "unknown")
        if encoding in {"weather0.1", "weather0.4"}:
            continue
        address = str(device.get("address") or "")
        command = str(device.get("command") or "")
        frame = IntertechnoFrame(bits="", encoding=encoding, address=address, command=command)
        entity = IntertechnoButtonEvent(entry, frame, device)
        entities[device_key] = entity
        initial_entities.append(entity)
    if initial_entities:
        async_add_entities(initial_entities)

    @callback
    def handle_signal(event: Event) -> None:
        event_data = event.data
        if event_data.get("source_id") != entry.data[CONF_SOURCE_ID]:
            return

        message = event_data.get("message")
        try:
            parsed_message = parse_signalduino_event_strict(event_data)
        except SignalDuinoError as err:
            _LOGGER.debug("Ignoring malformed SignalDuino event payload: %s", event_data)
            diagnostics = ms_diagnostics(message)
            diagnostics["last_error"] = err.code
            _record_rf_diagnostics(hass, entry, **diagnostics)
            return
        if parsed_message.message_type.value != "MS":
            _LOGGER.debug("Ignoring unsupported SignalDuino message type: %s", event_data)
            return
        message = parsed_message.raw

        frames = decode_itv1_ms(message)
        if not frames:
            frames = decode_freetec32_1_ms(message)
        if not frames:
            frames = decode_doorbell41_ms(message)
        if not frames:
            frames = decode_weather0_4_ms(message)
        if not frames:
            frames = decode_weather0_1_ms(message)
        if not frames:
            frames = decode_doorbell_ms(message)
        if not frames:
            _LOGGER.warning("SignalDuino MS frame not decoded: %s", message)
            diagnostics = ms_diagnostics(message)
            diagnostics["status"] = "decode_failed"
            diagnostics["last_error"] = "unsupported_frame"
            _record_rf_diagnostics(hass, entry, **diagnostics)
            return

        options = entry.options
        whitelist = set(options.get(CONF_PROTOCOL_WHITELIST, []))
        approved = dict(options.get(CONF_APPROVED_DEVICES, {}))
        pending = dict(options.get(CONF_PENDING_DEVICES, {}))
        now = monotonic()
        learning_active = learning_is_active(entry.runtime_data, now)

        for frame in frames:
            protocol_id = protocol_id_for_encoding(frame.encoding)
            if protocol_id not in whitelist:
                _record_rf_diagnostics(
                    hass,
                    entry,
                    **{
                        **ms_diagnostics(message),
                        "status": "protocol_disabled",
                        "last_error": f"protocol_{protocol_id}",
                        "last_protocol": protocol_id,
                    },
                )
                log = _LOGGER.warning if learning_active else _LOGGER.debug
                log(
                    "Ignoring decoded protocol %s frame during %s: protocol is not enabled (%s)",
                    protocol_id,
                    "learning" if learning_active else "normal operation",
                    frame.device_key,
                )
                continue

            matched_device_key = _matching_device_key(frame, approved)
            device = approved.get(matched_device_key) if matched_device_key else None
            if device is None:
                if not learning_active:
                    continue

                is_new_candidate = frame.device_key not in pending
                pending[frame.device_key] = {
                    "protocol_id": protocol_id,
                    "encoding": frame.encoding,
                    "address": frame.address,
                    "command": frame.command,
                    "raw_bits": frame.bits,
                    "name": None,
                    "role": None,
                    "area_id": None,
                }
                updated_options = dict(options)
                updated_options[CONF_PENDING_DEVICES] = pending
                hass.config_entries.async_update_entry(
                    entry, options=updated_options
                )
                if is_new_candidate:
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
                        **ms_diagnostics(message),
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
                    **ms_diagnostics(message),
                    "status": "ok",
                    "last_error": None,
                    "last_protocol": protocol_id,
                    "last_address": _display_address(frame),
                },
            )

            if frame.encoding in {"weather0.1", "weather0.4"}:
                reading = (
                    decode_weather0_1_payload(frame.bits)
                    if frame.encoding == "weather0.1"
                    else decode_weather0_4_payload(frame.bits)
                )
                if reading is not None:
                    update_key = matched_device_key or frame.device_key
                    entry.runtime_data.weather_readings[update_key] = reading
                    for listener in tuple(entry.runtime_data.weather_listeners):
                        listener(update_key, reading)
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


class IntertechnoButtonEvent(EventEntity):
    """An event entity representing one learned Intertechno-compatible sender."""

    _attr_has_entity_name = True
    _attr_event_types = [EVENT_TYPE_BUTTON_PRESSED]

    def __init__(
        self,
        entry: ConfigEntry,
        first_frame: IntertechnoFrame,
        device: dict[str, str | None],
    ) -> None:
        self._attr_unique_id = (
            f"{entry.entry_id}_{first_frame.device_key}_button_event"
        )
        self._role = device.get("role") or "button"
        self._protocol_id = str(
            device.get("protocol_id") or protocol_id_for_encoding(first_frame.encoding)
        )

        device_name = device.get("name")
        self._device_key = first_frame.device_key
        self._device_identifier = gateway_device_identifier(
            entry.data[CONF_SOURCE_ID], self._device_key
        )
        device_identifiers = {(DOMAIN, self._device_identifier)}

        if self._role == "bell":
            self._attr_translation_key = "doorbell"
            self._attr_device_class = EventDeviceClass.DOORBELL
            self._attr_event_types = ["ring"]
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, first_frame.device_key)},
                name=device_name or f"SignalDuino {_display_address(first_frame)}",
                manufacturer="SignalDuino",
                model=f"Protocol {self._protocol_id} / {first_frame.encoding}",
            )
        elif self._role == "remote":
            self._attr_translation_key = "remote"
            self._attr_device_class = None
            self._attr_event_types = [EVENT_TYPE_BUTTON_PRESSED]
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, first_frame.device_key)},
                name=device_name or f"SignalDuino remote {_display_address(first_frame)}",
                model=f"{protocol_name_for_id(self._protocol_id)} / {first_frame.encoding} (protocol {self._protocol_id})",
            )
        else:
            self._attr_translation_key = "button"
            self._attr_device_class = EventDeviceClass.BUTTON
            self._attr_event_types = [EVENT_TYPE_BUTTON_PRESSED]
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, first_frame.device_key)},
                name=device_name or f"SignalDuino sender {_display_address(first_frame)}",
                model=(
                    f"{first_frame.encoding.upper()} compatible "
                    f"(protocol {self._protocol_id})"
                ),
            )
        self._pending_frames: list[IntertechnoFrame] = []
        self._added = False
        self._last_frame_bits: str | None = None
        self._last_frame_time = 0.0

    async def async_added_to_hass(self) -> None:
        """Publish the frame that caused this entity to be created."""
        await super().async_added_to_hass()
        self._added = True
        for frame in self._pending_frames:
            self.publish_frame(frame)
        self._pending_frames.clear()

        if self._area_id:
            registry = dr.async_get(self.hass)
            device_entry = registry.async_get_device(
                identifiers={(DOMAIN, self._device_identifier)}
            )
            if device_entry is not None:
                registry.async_update_device(
                    device_entry.id,
                    area_id=self._area_id,
                )

    @callback
    def queue_frame(self, frame: IntertechnoFrame) -> None:
        """Hold the initial event until Home Assistant has added the entity."""
        self._pending_frames.append(frame)

    @callback
    def publish_frame(self, frame: IntertechnoFrame) -> None:
        """Fire a deduplicated button event with its decoded code."""
        if not self._added:
            self.queue_frame(frame)
            return

        now = monotonic()
        dedup_key = frame.device_key if self._role == "bell" else frame.bits
        if (
            dedup_key == self._last_frame_bits
            and now - self._last_frame_time < REPEAT_WINDOW_SECONDS
        ):
            return

        self._last_frame_bits = dedup_key
        self._last_frame_time = now
        event_type = "ring" if self._role == "bell" else EVENT_TYPE_BUTTON_PRESSED
        self._trigger_event(
            event_type,
            {
                "protocol_id": self._protocol_id,
                "encoding": frame.encoding,
                "address": frame.address,
                "command_code": frame.command,
                "raw_bits": frame.bits,
            },
        )
        self.async_write_ha_state()


class GatewayActivityEvent(EventEntity):
    """Expose RF gateway learning activities in the Home Assistant log."""

    _attr_has_entity_name = True
    _attr_translation_key = "gateway_activity"
    _attr_event_types = [
        "learning_started",
        "sender_detected",
        "sender_approved",
        "sender_rejected",
        "sender_removed",
        "learning_ended",
    ]

    def __init__(self, entry: ConfigEntry) -> None:
        self.hass_entry = entry
        self._attr_unique_id = f"{entry.entry_id}_gateway_activity"
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, f"gateway_{entry.data[CONF_SOURCE_ID]}")},
            name=f"SignalDuino {entry.data[CONF_SOURCE_ID]}",
            manufacturer="SignalDuino",
            model="SignalDuino Gateway",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        unsubscribe = self.hass.bus.async_listen(ACTIVITY_EVENT, self._handle_activity)
        self.hass_entry.async_on_unload(unsubscribe)

    @callback
    def _handle_activity(self, event: Event) -> None:
        if event.data.get("entry_id") != self.hass_entry.entry_id:
            return
        activity = event.data.get("activity")
        if activity not in self._attr_event_types:
            return
        payload = dict(event.data)
        payload.pop("entry_id", None)
        payload.pop("activity", None)
        self._trigger_event(activity, payload)
        self.async_write_ha_state()