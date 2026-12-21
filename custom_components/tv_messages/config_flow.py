"""UI setup: tick the TVs to send messages to."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import webhook
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

from .const import CONF_TVS, CONF_WEBHOOK_ID, DOMAIN
from .routes import ROUTES


def supported_tvs(hass: HomeAssistant) -> list[str]:
    """Enabled media_player entities from integrations we can message."""
    return sorted(
        entry.entity_id
        for entry in er.async_get(hass).entities.values()
        if entry.domain == "media_player"
        and entry.platform in ROUTES
        and entry.disabled_by is None
    )


def tvs_schema(default: list[str]) -> vol.Schema:
    """A multi-select of supported TVs."""
    return vol.Schema(
        {
            vol.Required(CONF_TVS, default=default): EntitySelector(
                EntitySelectorConfig(
                    filter=[
                        {"integration": platform, "domain": "media_player"}
                        for platform in ROUTES
                    ],
                    multiple=True,
                )
            )
        }
    )


def platform_list() -> str:
    """Supported TV platforms, for the form text."""
    return ", ".join(route.label for route in ROUTES.values())


class TvMessagesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up TV Messages."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick the TVs."""
        tvs = supported_tvs(self.hass)
        if not tvs:
            return self.async_abort(
                reason="no_tvs", description_placeholders={"platforms": platform_list()}
            )
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input[CONF_TVS]:
                errors["base"] = "pick_a_tv"
            else:
                webhook_id = webhook.async_generate_id()
                from . import webhook_url  # noqa: PLC0415

                return self.async_create_entry(
                    title="TV Messages",
                    data={CONF_WEBHOOK_ID: webhook_id},
                    options={CONF_TVS: user_input[CONF_TVS]},
                    description_placeholders={
                        "webhook_url": webhook_url(self.hass, webhook_id)
                    },
                )
        return self.async_show_form(
            step_id="user",
            data_schema=tvs_schema(tvs),
            errors=errors,
            description_placeholders={"platforms": platform_list()},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> TvMessagesOptionsFlow:
        """Change the TVs later."""
        return TvMessagesOptionsFlow()


class TvMessagesOptionsFlow(OptionsFlowWithReload):
    """Change which TVs get messages; show the phone webhook URL."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick the TVs again."""
        from . import webhook_url  # noqa: PLC0415

        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_TVS]:
                return self.async_create_entry(data={CONF_TVS: user_input[CONF_TVS]})
            errors["base"] = "pick_a_tv"
        return self.async_show_form(
            step_id="init",
            data_schema=tvs_schema(self.config_entry.options.get(CONF_TVS, [])),
            errors=errors,
            description_placeholders={
                "webhook_url": webhook_url(
                    self.hass, self.config_entry.data[CONF_WEBHOOK_ID]
                ),
                "platforms": platform_list(),
            },
        )
