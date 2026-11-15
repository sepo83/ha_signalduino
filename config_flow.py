"""Config flow for SignalDuino."""

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.selector import TextSelector

from .const import CONF_SOURCE_ID, DOMAIN


class SignalDuinoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up SignalDuino from an ESPHome MS event source."""

    VERSION = 1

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