"""Config flow for SignalDuino."""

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
    CONF_LEARNING_DURATION,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    CONF_ROLE,
    CONF_SELECTED_CANDIDATE,
    CONF_SOURCE_ID,
    DOMAIN,
)
from .protocols import (
    DEFAULT_PROTOCOL_IDS,
    LEARNING_DURATIONS,
    PROTOCOLS,
    roles_for_encoding,
)
from .notifications import candidate_notification_id, fire_activity


class SignalDuinoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up SignalDuino from an ESPHome MS event source."""

    VERSION = 1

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

            await self.async_set_unique_id(source_id)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=f"SignalDuino ({source_id})",
                data={CONF_SOURCE_ID: source_id},
            )

        return self.async_show_form(step_id="user", data_schema=self._schema())

    @staticmethod
    def _schema() -> vol.Schema:
        return vol.Schema(
            {
                vol.Required(CONF_SOURCE_ID, default="rf-gateway-433"): TextSelector()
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
        if user_input is not None:
            self._draft_options = {
                **current_options,
                CONF_PROTOCOL_WHITELIST: user_input[CONF_PROTOCOL_WHITELIST],
                CONF_LEARNING_DURATION: int(user_input[CONF_LEARNING_DURATION]),
            }
            self._selected_candidate = user_input.get(CONF_SELECTED_CANDIDATE, "")
            pending = current_options.get(CONF_PENDING_DEVICES, {})
            if self._selected_candidate in pending:
                self._candidate = pending[self._selected_candidate]
                return await self.async_step_confirm_device()

            result = self.async_create_entry(title="", data=self._draft_options)
            self.hass.async_create_task(
                self.hass.config_entries.async_reload(self.config_entry.entry_id)
            )
            return result

        pending_candidates = current_options.get(CONF_PENDING_DEVICES, {})
        schema: dict[vol.Marker, Any] = {
            vol.Required(
                CONF_PROTOCOL_WHITELIST,
                default=current_options.get(
                    CONF_PROTOCOL_WHITELIST, list(DEFAULT_PROTOCOL_IDS)
                ),
            ): SelectSelector(
                {
                    "options": [
                        {"value": protocol_id, "label": f"{protocol_id} - {name}"}
                        for protocol_id, name in PROTOCOLS.items()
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
                        for seconds, label in LEARNING_DURATIONS.items()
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
                approved = dict(updated_options.get(CONF_APPROVED_DEVICES, {}))
                device_name = user_input[CONF_DEVICE_NAME].strip()
                available_roles = roles_for_encoding(str(self._candidate["encoding"]))
                device_role = user_input.get(CONF_ROLE)
                if device_role not in available_roles:
                    device_role = (
                        "weather" if "weather" in available_roles else "button"
                    )
                approved[self._selected_candidate] = {
                    **self._candidate,
                    "name": device_name,
                    "role": device_role,
                    "area_id": user_input.get(CONF_AREA_ID),
                }
                updated_options[CONF_APPROVED_DEVICES] = approved
                fire_activity(
                    self.hass,
                    self.config_entry.entry_id,
                    "sender_approved",
                    sensor_id=self._selected_candidate,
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
            self.hass.async_create_task(
                self.hass.config_entries.async_reload(self.config_entry.entry_id)
            )
            return result

        default_name = (
            f"{self._candidate['encoding']} {self._candidate['address']}"
        )
        available_roles = roles_for_encoding(str(self._candidate["encoding"]))
        default_role = "weather" if "weather" in available_roles else "button"
        return self.async_show_form(
            step_id="confirm_device",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_APPROVE_CANDIDATE, default=True): BooleanSelector(),
                    vol.Required(CONF_DEVICE_NAME, default=default_name): TextSelector(),
                    vol.Required(CONF_ROLE, default=default_role): SelectSelector(
                        {
                            "options": [
                                {"value": role, "label": label}
                                for role, label in available_roles.items()
                            ],
                            "mode": SelectSelectorMode.DROPDOWN,
                        }
                    ),
                    vol.Optional(CONF_AREA_ID): AreaSelector(),
                }
            ),
            description_placeholders={
                "protocol_id": str(self._candidate["protocol_id"]),
                "address": str(self._candidate["address"]),
                "command": str(self._candidate["command"]),
            },
        )