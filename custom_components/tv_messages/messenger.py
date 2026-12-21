"""Send a message to one or more TVs, skipping the ones that are off."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import OFF_STATES
from .routes import route_for

_LOGGER = logging.getLogger(__name__)


@dataclass
class SendResult:
    """What happened for each TV."""

    sent: list[str] = field(default_factory=list)
    off: list[str] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    names: dict[str, str] = field(default_factory=dict)

    @property
    def any_sent(self) -> bool:
        """Return True if at least one TV got the message."""
        return bool(self.sent)

    def summary(self) -> str:
        """A short sentence for people: toasts, the card, the phone."""

        def names(ids: list[str]) -> str:
            return ", ".join(self.names.get(i, i) for i in ids)

        parts: list[str] = []
        if self.sent:
            parts.append(f"Sent to {names(self.sent)}.")
        if self.off:
            verb = "is" if len(self.off) == 1 else "are"
            parts.append(f"{names(self.off)} {verb} off.")
        if self.failed:
            parts.append(f"Couldn't send to {names(list(self.failed))}.")
        if self.unsupported:
            parts.append(f"{names(self.unsupported)} can't show messages.")
        return " ".join(parts) or "No TVs are set up."

    def as_dict(self) -> dict:
        """Service response."""
        return {
            "sent": self.sent,
            "off": self.off,
            "unsupported": self.unsupported,
            "failed": self.failed,
            "summary": self.summary(),
        }


def tv_name(hass: HomeAssistant, entity_id: str) -> str:
    """Friendly name of a TV, falling back to its entity ID."""
    state = hass.states.get(entity_id)
    return state.name if state else entity_id


def is_on(hass: HomeAssistant, entity_id: str) -> bool:
    """Return True if the TV looks able to show a message."""
    state = hass.states.get(entity_id)
    return state is not None and state.state not in OFF_STATES


async def async_send(hass: HomeAssistant, tvs: list[str], message: str) -> SendResult:
    """Send the message to every TV in the list that is on."""
    result = SendResult()
    for entity_id in tvs:
        result.names[entity_id] = tv_name(hass, entity_id)
        route = route_for(hass, entity_id)
        if route is None:
            result.unsupported.append(entity_id)
        elif not is_on(hass, entity_id):
            result.off.append(entity_id)
        else:
            try:
                await route.send(hass, entity_id, message)
            except HomeAssistantError as err:
                _LOGGER.warning("Couldn't send to %s: %s", entity_id, err)
                result.failed[entity_id] = str(err)
            else:
                result.sent.append(entity_id)
    return result
