"""End-to-end tests: setup flow, action, notify entities, webhook, card info."""

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.tv_messages.const import CONF_TVS, CONF_WEBHOOK_ID, DOMAIN

from .conftest import LG, LG2


async def setup_entry(hass: HomeAssistant, tvs: list[str]):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TVS: tvs}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return hass.config_entries.async_entries(DOMAIN)[0]


async def test_no_tvs_aborts(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_tvs"


async def test_flow_defaults_to_all_supported_tvs(hass: HomeAssistant, tvs) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    key = next(iter(result["data_schema"].schema))
    assert key.default() == sorted([LG, LG2])


async def test_send_skips_tv_that_is_off(hass: HomeAssistant, tvs) -> None:
    await setup_entry(hass, [LG, LG2])
    resp = await hass.services.async_call(
        DOMAIN, "send", {"message": "Dinner"}, blocking=True, return_response=True
    )
    assert resp["sent"] == [LG]
    assert resp["off"] == [LG2]
    assert resp["summary"] == "Sent to LG TV. Bedroom LG is off."
    assert len(tvs) == 1
    assert tvs[0].data["entity_id"] == LG
    assert tvs[0].data["command"] == "system.notifications/createToast"
    assert tvs[0].data["payload"]["message"] == "Dinner"


async def test_all_off_raises(hass: HomeAssistant, tvs) -> None:
    await setup_entry(hass, [LG2])
    with pytest.raises(HomeAssistantError, match="Bedroom LG is off"):
        await hass.services.async_call(DOMAIN, "send", {"message": "Hi"}, blocking=True)
    assert not tvs


async def test_empty_message_and_unknown_tv(hass: HomeAssistant, tvs) -> None:
    await setup_entry(hass, [LG])
    with pytest.raises(ServiceValidationError, match="empty"):
        await hass.services.async_call(DOMAIN, "send", {"message": "  "}, blocking=True)
    with pytest.raises(ServiceValidationError, match="Not set up"):
        await hass.services.async_call(
            DOMAIN, "send", {"message": "x", "tvs": [LG2]}, blocking=True
        )


async def test_notify_entities(hass: HomeAssistant, tvs) -> None:
    await setup_entry(hass, [LG, LG2])
    assert hass.states.get("notify.tv_messages_lg_tv")
    assert hass.states.get("notify.tv_messages_all_tvs")
    await hass.services.async_call(
        "notify",
        "send_message",
        {"entity_id": "notify.tv_messages_all_tvs", "message": "Hello", "title": "Mum"},
        blocking=True,
    )
    assert tvs[0].data["payload"]["message"] == "Mum: Hello"
    with pytest.raises(HomeAssistantError, match="is off"):
        await hass.services.async_call(
            "notify",
            "send_message",
            {"entity_id": "notify.tv_messages_bedroom_lg", "message": "Hello"},
            blocking=True,
        )


async def test_webhook_reports_back(
    hass: HomeAssistant, tvs, hass_client_no_auth
) -> None:
    entry = await setup_entry(hass, [LG, LG2])
    client = await hass_client_no_auth()
    url = f"/api/webhook/{entry.data[CONF_WEBHOOK_ID]}"

    resp = await client.post(url, json={"message": "Bedtime"})
    assert resp.status == 200
    assert await resp.text() == "Sent to LG TV. Bedroom LG is off."

    resp = await client.post(url, json={"message": "Hi", "tv": "bedroom lg"})
    assert await resp.text() == "Bedroom LG is off."

    resp = await client.post(url, data="plain text works")
    assert await resp.text() == "Sent to LG TV. Bedroom LG is off."
    assert tvs[-1].data["payload"]["message"] == "plain text works"

    resp = await client.post(url, json={"message": "x", "tv": "kitchen"})
    assert await resp.text() == "No TV called kitchen is set up."

    resp = await client.post(url, json={})
    assert await resp.text() == "The message is empty"


async def test_card_info(hass: HomeAssistant, tvs, hass_ws_client) -> None:
    await setup_entry(hass, [LG, LG2])
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tv_messages/info"})
    msg = await ws.receive_json()
    assert msg["success"]
    assert [t["entity_id"] for t in msg["result"]["tvs"]] == [LG, LG2]
    assert msg["result"]["tvs"][0]["on"] is True
    assert "/api/webhook/" in msg["result"]["webhook_url"]


async def test_options_change_tvs_and_unload(hass: HomeAssistant, tvs) -> None:
    entry = await setup_entry(hass, [LG, LG2])
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert "/api/webhook/" in result["description_placeholders"]["webhook_url"]
    await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_TVS: [LG]}
    )
    await hass.async_block_till_done()
    assert (
        hass.states.get("notify.tv_messages_all_tvs") is None
        or hass.states.get("notify.tv_messages_all_tvs").state == "unavailable"
    )
    assert await hass.config_entries.async_unload(entry.entry_id)
