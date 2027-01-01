"""Config flow for HA SignalDuino."""

from typing import Any

import voluptuous as vol

from homeassistant.components import persistent_notification
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    AreaSelector,
    BooleanSelector,
    SelectSelector,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_APPROVE_CANDIDATE,
    CONF_APPROVED_DEVICES,
    CONF_AREA_ID,
    CONF_DEVICE_NAME,
    CONF_GATEWAY_CAN_RECEIVE,
    CONF_GATEWAY_CAN_TRANSMIT,
    CONF_GATEWAY_FREQUENCY_HZ,
    CONF_LEARNING_DURATION,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    CONF_ROLE,
    CONF_SELECTED_CANDIDATE,
    CONF_SOURCE_ID,
    CONFIG_ENTRY_VERSION,
    DEFAULT_GATEWAY_FREQUENCY_HZ,
    DEFAULT_LEARNING_DURATION,
    DOMAIN,
    OPTIONS_SCHEMA_VERSION,
    CONF_OPTIONS_SCHEMA_VERSION,
    SUPPORTED_GATEWAY_FREQUENCIES_HZ,
)
from .protocols import (
    LEARNING_DURATIONS,
    default_protocol_ids_for_frequency,
    localized_device_roles,
    localized_duration_labels,
    localized_protocols,
    protocols_for_frequency,
    roles_for_encoding,
)
from .notifications import candidate_notification_id, fire_activity
from .device_options import approve_pending_device


class SignalDuinoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up HA SignalDuino from an ESPHome MS event source."""

    VERSION = CONFIG_ENTRY_VERSION

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the gateway options flow."""
        return SignalDuinoOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select the source ID configured in the ESPHome YAML."""
        if user_input is not None:
            source_id = user_input[CONF_SOURCE_ID].strip()
            if not source_id:
                return self.async_show_form(
                    step_id="user",
                    data_schema=self._schema(),
                    errors={CONF_SOURCE_ID: "invalid_source_id"},
                )

            try:
                frequency_hz = int(user_input[CONF_GATEWAY_FREQUENCY_HZ])
            except (TypeError, ValueError):
                frequency_hz = 0
            if frequency_hz not in SUPPORTED_GATEWAY_FREQUENCIES_HZ:
                return self.async_show_form(
                    step_id="user",
                    data_schema=self._schema(),
                    errors={CONF_GATEWAY_FREQUENCY_HZ: "invalid_gateway_frequency"},
                )

            await self.async_set_unique_id(source_id)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=f"HA SignalDuino ({source_id})",
                data={
                    CONF_SOURCE_ID: source_id,
                    CONF_GATEWAY_FREQUENCY_HZ: frequency_hz,
                    CONF_GATEWAY_CAN_RECEIVE: bool(
                        user_input[CONF_GATEWAY_CAN_RECEIVE]
                    ),
                    CONF_GATEWAY_CAN_TRANSMIT: bool(
                        user_input[CONF_GATEWAY_CAN_TRANSMIT]
                    ),
                },
                options={
                    CONF_OPTIONS_SCHEMA_VERSION: OPTIONS_SCHEMA_VERSION,
                    CONF_PROTOCOL_WHITELIST: list(
                        default_protocol_ids_for_frequency(frequency_hz)
                    ),
                    CONF_LEARNING_DURATION: DEFAULT_LEARNING_DURATION,
                    CONF_PENDING_DEVICES: {},
                    CONF_APPROVED_DEVICES: {},
                },
            )

        return self.async_show_form(step_id="user", data_schema=self._schema())

    @staticmethod
    def _schema() -> vol.Schema:
        return vol.Schema(
            {
                vol.Required(CONF_SOURCE_ID, default="rf-gateway-433"): TextSelector(),
                vol.Required(
                    CONF_GATEWAY_FREQUENCY_HZ,
                    default=str(DEFAULT_GATEWAY_FREQUENCY_HZ),
                ): SelectSelector(
                    {
                        "options": [
                            {
                                "value": str(frequency_hz),
                                "label": f"{frequency_hz / 1_000_000:.2f} MHz",
                            }
                            for frequency_hz in SUPPORTED_GATEWAY_FREQUENCIES_HZ
                        ],
                        "mode": SelectSelectorMode.DROPDOWN,
                    }
                ),
                vol.Required(CONF_GATEWAY_CAN_RECEIVE, default=True): BooleanSelector(),
                vol.Required(CONF_GATEWAY_CAN_TRANSMIT, default=False): BooleanSelector(),
             }
         )

class SignalDuinoOptionsFlow(OptionsFlow):
    """Configure protocol filtering and review learned radio devices."""

    _draft_options: dict[str, Any]
    _selected_candidate: str
    _candidate: dict[str, Any]

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select allowed protocols and choose a learned device to review."""
        current_options = dict(self.config_entry.options)
        frequency_hz = self.config_entry.data.get(CONF_GATEWAY_FREQUENCY_HZ)
        compatible_protocol_ids = set(protocols_for_frequency(frequency_hz))
        if user_input is not None:
            selected_protocol_ids = user_input[CONF_PROTOCOL_WHITELIST]
            unsupported_protocol_ids = (
                set(selected_protocol_ids) - compatible_protocol_ids
            )
            if unsupported_protocol_ids:
                result = await self.async_step_init()
                result["errors"] = {CONF_PROTOCOL_WHITELIST: "unsupported_protocol"}
                return result
            self._draft_options = {
                **current_options,
                CONF_PROTOCOL_WHITELIST: selected_protocol_ids,
                CONF_LEARNING_DURATION: int(user_input[CONF_LEARNING_DURATION]),
            }
            self._selected_candidate = user_input.get(CONF_SELECTED_CANDIDATE, "")
            pending = current_options.get(CONF_PENDING_DEVICES, {})
            if self._selected_candidate in pending:
                self._candidate = pending[self._selected_candidate]
                return await self.async_step_confirm_device()

            result = self.async_create_entry(title="", data=self._draft_options)
            return result

        pending_candidates = current_options.get(CONF_PENDING_DEVICES, {})
        protocol_labels = localized_protocols(
            self.hass.config.language,
            frequency_hz,
        )
        duration_labels = localized_duration_labels(self.hass.config.language)
        schema: dict[vol.Marker, Any] = {
            vol.Required(
                CONF_PROTOCOL_WHITELIST,
                default=[
                    protocol_id
                    for protocol_id in current_options.get(
                        CONF_PROTOCOL_WHITELIST,
                        list(default_protocol_ids_for_frequency(frequency_hz)),
                    )
                    if protocol_id in compatible_protocol_ids
                ],
            ): SelectSelector(
                {
                    "options": [
                        {"value": protocol_id, "label": f"{protocol_id} - {name}"}
                        for protocol_id, name in protocol_labels.items()
                    ],
                    "multiple": True,
                    "mode": SelectSelectorMode.LIST,
                }
            ),
            vol.Required(
                CONF_LEARNING_DURATION,
                default=str(
                    current_options.get(
                        CONF_LEARNING_DURATION, next(iter(LEARNING_DURATIONS))
                    )
                ),
            ): SelectSelector(
                {
                    "options": [
                        {"value": str(seconds), "label": label}
                        for seconds, label in duration_labels.items()
                    ],
                    "mode": SelectSelectorMode.DROPDOWN,
                }
            ),
        }
        if pending_candidates:
            schema[vol.Optional(CONF_SELECTED_CANDIDATE)] = SelectSelector(
                {
                    "options": [
                        {
                            "value": key,
                            "label": (
                                f"{candidate['protocol_id']} - "
                                f"{candidate['address']} ({candidate['encoding']})"
                            ),
                        }
                        for key, candidate in pending_candidates.items()
                    ],
                    "mode": SelectSelectorMode.DROPDOWN,
                }
            )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(schema),
            description_placeholders={
                "pending_count": str(len(pending_candidates)),
            },
        )

    async def async_step_confirm_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Approve or discard a sender discovered during learning mode."""
        if user_input is not None:
            updated_options = dict(self._draft_options)
            pending = dict(updated_options.get(CONF_PENDING_DEVICES, {}))
            pending.pop(self._selected_candidate, None)
            updated_options[CONF_PENDING_DEVICES] = pending
            persistent_notification.async_dismiss(
                self.hass,
                candidate_notification_id(
                    self.config_entry.entry_id,
                    self._selected_candidate,
                ),
            )

            if user_input[CONF_APPROVE_CANDIDATE]:
                device_name = user_input[CONF_DEVICE_NAME].strip()
                available_roles = roles_for_encoding(str(self._candidate["encoding"]))
                device_role = (
                    next(iter(available_roles))
                    if len(available_roles) == 1
                    else user_input.get(CONF_ROLE)
                )
                if device_role not in available_roles:
                    device_role = "button"
                updated_options = approve_pending_device(
                    updated_options,
                    self._selected_candidate,
                    self._candidate,
                    device_name,
                    device_role,
                    user_input.get(CONF_AREA_ID),
                )
                fire_activity(
                    self.hass,
                    self.config_entry.entry_id,
                    "sender_approved",
                    sensor_id=self._selected_candidate,
                    protocol_id=str(self._candidate["protocol_id"]),
                    encoding=str(self._candidate["encoding"]),
                    name=device_name,
                    role=device_role,
                )
            else:
                fire_activity(
                    self.hass,
                    self.config_entry.entry_id,
                    "sender_rejected",
                    sensor_id=self._selected_candidate,
                )
            result = self.async_create_entry(title="", data=updated_options)
            return result

        default_name = (
            f"{self._candidate['encoding']} {self._candidate['address']}"
        )
        available_roles = roles_for_encoding(str(self._candidate["encoding"]))
        role_labels = localized_device_roles(self.hass.config.language)
        schema: dict[vol.Marker, Any] = {
            vol.Required(CONF_APPROVE_CANDIDATE, default=True): BooleanSelector(),
            vol.Required(CONF_DEVICE_NAME, default=default_name): TextSelector(),
        }
        if len(available_roles) > 1:
            schema[vol.Required(CONF_ROLE, default="button")] = SelectSelector(
                {
                    "options": [
                        {"value": role, "label": role_labels[role]}
                        for role in available_roles
                    ],
                    "mode": SelectSelectorMode.DROPDOWN,
                }
            )
        schema[vol.Optional(CONF_AREA_ID)] = AreaSelector()
        return self.async_show_form(
            step_id="confirm_device",
            data_schema=vol.Schema(schema),
            description_placeholders={
                "protocol_id": str(self._candidate["protocol_id"]),
                "address": str(self._candidate["address"]),
                "command": str(self._candidate["command"]),
            },
        )