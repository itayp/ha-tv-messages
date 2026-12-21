"""Fixtures: a fake LG TV and a recorder for the webOS command action."""

from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockModule, mock_integration

LG = "media_player.lg_tv"
LG2 = "media_player.bedroom_lg"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    return


@pytest.fixture(autouse=True)
def no_frontend(hass: HomeAssistant):
    """The test env has no frontend build; skip registering the card."""
    mock_integration(hass, MockModule("frontend"))
    with (
        patch("custom_components.tv_messages.add_extra_js_url"),
        patch(
            "homeassistant.components.http.HomeAssistantHTTP.async_register_static_paths"
        ),
    ):
        yield


@pytest.fixture
async def tvs(hass: HomeAssistant):
    """Two LG TVs (one on, one off) and a recorder for webostv.command."""
    reg = er.async_get(hass)
    reg.async_get_or_create(
        "media_player", "webostv", "lg1", suggested_object_id="lg_tv"
    )
    reg.async_get_or_create(
        "media_player", "webostv", "lg2", suggested_object_id="bedroom_lg"
    )
    hass.states.async_set(LG, "on", {"friendly_name": "LG TV"})
    hass.states.async_set(LG2, "off", {"friendly_name": "Bedroom LG"})
    calls: list[ServiceCall] = []

    async def record(call: ServiceCall) -> None:
        calls.append(call)

    hass.services.async_register("webostv", "command", record)
    return calls
