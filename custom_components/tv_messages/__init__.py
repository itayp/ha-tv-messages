"""TV Messages: send text messages to the TVs in your home."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import voluptuous as vol
from aiohttp import web
from homeassistant.components import webhook, websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.network import NoURLAvailableError
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import (
    ATTR_MESSAGE,
    ATTR_TVS,
    CARD_URL,
    CONF_TVS,
    CONF_WEBHOOK_ID,
    DOMAIN,
    SERVICE_SEND,
)
from .messenger import SendResult, async_send, is_on, tv_name
from .routes import route_for

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.NOTIFY]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SEND_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_MESSAGE): cv.string,
        vol.Optional(ATTR_TVS): cv.entity_ids,
    }
)


def configured_tvs(entry: ConfigEntry) -> list[str]:
    """TVs the user ticked in the setup flow."""
    return list(entry.options.get(CONF_TVS, []))


def webhook_url(hass: HomeAssistant, webhook_id: str) -> str:
    """Local URL phones post to."""
    try:
        return webhook.async_generate_url(
            hass, webhook_id, allow_external=False, prefer_external=False
        )
    except NoURLAvailableError:
        return webhook.async_generate_path(webhook_id)


def _loaded_entry(hass: HomeAssistant) -> ConfigEntry:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise HomeAssistantError("TV Messages isn't set up")
    return entries[0]


def pick_tvs(entry: ConfigEntry, wanted: list[str] | None) -> list[str]:
    """Narrow the configured TVs to the ones asked for (all if none)."""
    tvs = configured_tvs(entry)
    if not wanted:
        return tvs
    unknown = [tv for tv in wanted if tv not in tvs]
    if unknown:
        raise ServiceValidationError(f"Not set up in TV Messages: {', '.join(unknown)}")
    return list(wanted)


async def async_send_or_raise(
    hass: HomeAssistant, tvs: list[str], message: str
) -> SendResult:
    """Send, and raise with a readable reason if no TV got it."""
    message = message.strip()
    if not message:
        raise ServiceValidationError("The message is empty")
    result = await async_send(hass, tvs, message)
    if not result.any_sent:
        raise HomeAssistantError(result.summary())
    return result


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the card, the action and the websocket command."""
    integration = await async_get_integration(hass, DOMAIN)
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                CARD_URL,
                str(Path(__file__).parent / "frontend" / "tv-messages-card.js"),
                cache_headers=False,
            )
        ]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={integration.version}")

    async def handle_send(call: ServiceCall) -> ServiceResponse:
        entry = _loaded_entry(hass)
        tvs = pick_tvs(entry, call.data.get(ATTR_TVS))
        result = await async_send_or_raise(hass, tvs, call.data[ATTR_MESSAGE])
        return result.as_dict() if call.return_response else None

    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND,
        handle_send,
        schema=SEND_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    websocket_api.async_register_command(hass, ws_info)
    return True


@websocket_api.websocket_command({vol.Required("type"): "tv_messages/info"})
@callback
def ws_info(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Tell the card which TVs there are (and admins the webhook URL)."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_result(msg["id"], {"tvs": [], "webhook_url": None})
        return
    entry = entries[0]
    tvs = [
        {
            "entity_id": tv,
            "name": tv_name(hass, tv),
            "on": is_on(hass, tv),
            "supported": route_for(hass, tv) is not None,
        }
        for tv in configured_tvs(entry)
    ]
    url = (
        webhook_url(hass, entry.data[CONF_WEBHOOK_ID])
        if connection.user.is_admin
        else None
    )
    connection.send_result(msg["id"], {"tvs": tvs, "webhook_url": url})


async def _read_webhook_body(request: web.Request) -> dict[str, Any]:
    """Accept JSON {"message": ..., "tv": ...} or plain text."""
    text = await request.text()
    try:
        data = json.loads(text)
    except ValueError:
        return {ATTR_MESSAGE: text}
    if isinstance(data, str):
        return {ATTR_MESSAGE: data}
    return data if isinstance(data, dict) else {}


def _match_tv(hass: HomeAssistant, entry: ConfigEntry, wanted: str) -> list[str]:
    """Find a configured TV by entity ID or friendly name (any case)."""
    wanted = wanted.strip().casefold()
    return [
        tv
        for tv in configured_tvs(entry)
        if wanted in (tv.casefold(), tv_name(hass, tv).casefold())
    ]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the notify entities and the phone webhook."""

    async def handle_webhook(
        hass: HomeAssistant, webhook_id: str, request: web.Request
    ) -> web.Response:
        # Always 200 with a sentence, so an iPhone Shortcut can show it.
        data = await _read_webhook_body(request)
        message = str(data.get(ATTR_MESSAGE) or "")
        tvs = configured_tvs(entry)
        if tv := data.get("tv"):
            tvs = _match_tv(hass, entry, str(tv))
            if not tvs:
                return web.Response(text=f"No TV called {tv} is set up.")
        try:
            result = await async_send_or_raise(hass, tvs, message)
        except HomeAssistantError as err:
            return web.Response(text=str(err))
        return web.Response(text=result.summary())

    webhook.async_register(
        hass,
        DOMAIN,
        "TV Messages",
        entry.data[CONF_WEBHOOK_ID],
        handle_webhook,
        local_only=True,
        allowed_methods=["POST"],
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove the webhook and entities."""
    webhook.async_unregister(hass, entry.data[CONF_WEBHOOK_ID])
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
