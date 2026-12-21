"""Per-platform routes that put a text message on a TV screen.

To add a platform, write a send function and add a Route to ROUTES, keyed
by the integration that owns the TV's media_player entity.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

SendFunc = Callable[[HomeAssistant, str, str], Awaitable[None]]


@dataclass(frozen=True)
class Route:
    """How to message one kind of TV."""

    platform: str
    label: str
    send: SendFunc


async def _send_webostv(hass: HomeAssistant, entity_id: str, message: str) -> None:
    """LG webOS: the same toast the webOS notify service shows."""
    await hass.services.async_call(
        "webostv",
        "command",
        {
            "entity_id": entity_id,
            "command": "system.notifications/createToast",
            "payload": {"message": message, "iconData": "", "iconExtension": ""},
        },
        blocking=True,
    )


ROUTES: dict[str, Route] = {
    "webostv": Route("webostv", "LG webOS", _send_webostv),
}


def route_for(hass: HomeAssistant, entity_id: str) -> Route | None:
    """Return the route for a TV entity, or None if it isn't supported."""
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return None
    return ROUTES.get(entry.platform)
