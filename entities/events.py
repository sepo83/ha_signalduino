"""HA SignalDuino event entities."""

from __future__ import annotations

from time import monotonic

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, callback
from homeassistant.helpers import device_registry as dr

from ..const import (
    CONF_SOURCE_ID,
    DOMAIN,
    EVENT_TYPE_BUTTON_PRESSED,
    REPEAT_WINDOW_SECONDS,
)
from ..device_options import gateway_device_identifier
from ..models import DecodedFrame
from ..notifications import ACTIVITY_EVENT
from ..protocols import format_frame_address, protocol_name_for_id
from .device_info import apply_sender_area, gateway_device_info, sender_device_info


def display_address(frame: DecodedFrame) -> str:
    """Return the user-facing stable frame address."""
    return format_frame_address(frame.encoding, frame.address)


class IntertechnoButtonEvent(EventEntity):
    """An event entity representing one learned compatible sender."""

    _attr_has_entity_name = True
    _attr_event_types = [EVENT_TYPE_BUTTON_PRESSED]

    def __init__(
        self, entry: ConfigEntry, first_frame: DecodedFrame, device: dict[str, str | None]
    ) -> None:
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{first_frame.device_key}_button_event"
        self._role = device.get("role") or "button"
        self._protocol_id = str(device.get("protocol_id") or first_frame.protocol_id)
        device_name = device.get("name")
        self._device_key = first_frame.device_key
        self._source_id = entry.data[CONF_SOURCE_ID]
        self._device_identifier = gateway_device_identifier(
            self._source_id, self._device_key
        )
        self._area_id = device.get("area_id")

        if self._role == "bell":
            self._attr_translation_key = "doorbell"
            self._attr_device_class = EventDeviceClass.DOORBELL
            self._attr_event_types = ["ring"]
            default_name = f"HA SignalDuino {display_address(first_frame)}"
        elif self._role == "remote":
            self._attr_translation_key = "remote"
            self._attr_device_class = None
            self._attr_event_types = [EVENT_TYPE_BUTTON_PRESSED]
            default_name = f"HA SignalDuino remote {display_address(first_frame)}"
        else:
            self._attr_translation_key = "button"
            self._attr_device_class = EventDeviceClass.BUTTON
            self._attr_event_types = [EVENT_TYPE_BUTTON_PRESSED]
            default_name = f"HA SignalDuino sender {display_address(first_frame)}"

        model = (
            f"Protocol {self._protocol_id} / {first_frame.encoding}"
            if self._role == "bell"
            else f"{protocol_name_for_id(self._protocol_id)} / "
            f"{first_frame.encoding} (protocol {self._protocol_id})"
        )
        self._attr_device_info = sender_device_info(
            entry.data[CONF_SOURCE_ID],
            self._device_key,
            name=device_name or default_name,
            model=model,
            gateway_device_id=entry.runtime_data.gateway_device_id,
        )
        self._pending_frames: list[DecodedFrame] = []
        self._added = False
        self._last_frame_bits: str | None = None
        self._last_frame_time = 0.0

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._added = True
        for frame in self._pending_frames:
            self.publish_frame(frame)
        self._pending_frames.clear()

        apply_sender_area(
            self.hass,
            self._entry.entry_id,
            self._source_id,
            self._device_key,
            self._area_id,
        )

    @callback
    def queue_frame(self, frame: DecodedFrame) -> None:
        self._pending_frames.append(frame)

    @callback
    def publish_frame(self, frame: DecodedFrame) -> None:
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
        self._attr_device_info = gateway_device_info(entry.data[CONF_SOURCE_ID])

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
