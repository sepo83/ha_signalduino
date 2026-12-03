"""Event entities for decoded SignalDuino frames."""

from __future__ import annotations

from collections.abc import Callable
import logging
from time import monotonic

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_SOURCE_ID,
    DOMAIN,
    ESPHOME_MS_EVENT,
    EVENT_TYPE_BUTTON_PRESSED,
    LEARNING_WINDOW_SECONDS,
    REQUIRED_LEARNING_FRAMES,
    REPEAT_WINDOW_SECONDS,
)
from .itv1 import (
    FrameConfirmer,
    IntertechnoFrame,
    decode_doorbell_ms,
    decode_itv1_ms,
    decode_doorbell41_ms,
    decode_freetec32_1_ms,
)

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0
FHEM_DOORBELL_EV1527_ADDRESSES = {
    "00110111000110111010",  # 371BA
    "10110110101100111010",  # B6B3A
}


def _is_doorbell_frame(frame: IntertechnoFrame) -> bool:
    return frame.encoding in {"doorbell", "doorbell41", "doorbell32.1"} or (
        frame.encoding == "ev1527"
        and frame.address in FHEM_DOORBELL_EV1527_ADDRESSES
    )


def _display_address(frame: IntertechnoFrame) -> str:
    if frame.encoding == "ev1527" and frame.address in FHEM_DOORBELL_EV1527_ADDRESSES:
        return f"{int(frame.address, 2):05X}"
    return frame.address


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Subscribe to ESPHome MS events and add recognized sender devices."""
    entities: dict[str, IntertechnoButtonEvent] = {}
    confirmer = FrameConfirmer(
        required_frames=REQUIRED_LEARNING_FRAMES,
        window_seconds=LEARNING_WINDOW_SECONDS,
    )

    @callback
    def handle_signal(event: Event) -> None:
        event_data = event.data
        if event_data.get("source_id") != entry.data[CONF_SOURCE_ID]:
            return

        message = event_data.get("message")
        if not isinstance(message, str) or not message.startswith("MS;"):
            _LOGGER.debug("Ignoring malformed SignalDuino event payload: %s", event_data)
            return

        _LOGGER.debug("SignalDuino: %s", message)
        frames = decode_itv1_ms(message)
        if not frames:
            frames = decode_freetec32_1_ms(message)
        if not frames:
            frames = decode_doorbell41_ms(message)
        if not frames:
            frames = decode_doorbell_ms(message)
        if not frames:
            _LOGGER.warning("SignalDuino MS frame not decoded: %s", message)
            return

        _LOGGER.debug("SignalDuino decoded %d frame(s): %s", len(frames), [frame.device_key for frame in frames])
        for frame in frames:
            entity = entities.get(frame.device_key)
            if entity is None:
                if not _is_doorbell_frame(frame):
                    if not confirmer.observe(frame):
                        continue

                entity = IntertechnoButtonEvent(entry, frame)
                entities[frame.device_key] = entity
                async_add_entities([entity])
                entity.queue_frame(frame)
            else:
                entity.publish_frame(frame)

    unsubscribe: Callable[[], None] = hass.bus.async_listen(
        ESPHOME_MS_EVENT, handle_signal
    )
    entry.async_on_unload(unsubscribe)


class IntertechnoButtonEvent(EventEntity):
    """An event entity representing one learned Intertechno-compatible sender."""

    _attr_has_entity_name = True
    _attr_device_class = EventDeviceClass.BUTTON
    _attr_event_types = [EVENT_TYPE_BUTTON_PRESSED]

    def __init__(self, entry: ConfigEntry, first_frame: IntertechnoFrame) -> None:
        self._attr_unique_id = (
            f"{entry.entry_id}_{first_frame.device_key}_button_event"
        )
        if _is_doorbell_frame(first_frame):
            self._attr_name = "Bell"
            self._attr_event_types = ["ring"]
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, first_frame.device_key)},
                name=f"Wireless doorbell {_display_address(first_frame)}",
                model=(
                    "EV1527 doorbell (FHEM address match)"
                    if first_frame.encoding == "ev1527"
                    else "SignalDuino wireless doorbell"
                ),
            )
        else:
            self._attr_name = "Button"
            self._attr_event_types = [EVENT_TYPE_BUTTON_PRESSED]
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, first_frame.device_key)},
                name=f"ITv1 sender {first_frame.address}",
                model=f"{first_frame.encoding.upper()} compatible (protocol 3)",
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
        dedup_key = (
            frame.device_key
            if _is_doorbell_frame(frame)
            else frame.bits
        )
        if (
            dedup_key == self._last_frame_bits
            and now - self._last_frame_time < REPEAT_WINDOW_SECONDS
        ):
            return

        self._last_frame_bits = dedup_key
        self._last_frame_time = now
        event_type = "ring" if _is_doorbell_frame(frame) else EVENT_TYPE_BUTTON_PRESSED
        protocol_id = (
            "32.1"
            if frame.encoding == "doorbell32.1"
            else (41 if frame.encoding == "doorbell41" else (0 if frame.encoding == "doorbell" else 3))
        )
        self._trigger_event(
            event_type,
            {
                "protocol_id": protocol_id,
                "encoding": frame.encoding,
                "address": _display_address(frame),
                "command_code": frame.command,
                "raw_bits": frame.bits,
            },
        )
        self.async_write_ha_state()