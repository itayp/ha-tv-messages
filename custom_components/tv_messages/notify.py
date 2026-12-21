"""One notify entity per TV, plus one for every TV that is on."""

from __future__ import annotations

from homeassistant.components.notify import NotifyEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import async_send_or_raise, configured_tvs
from .const import DOMAIN
from .messenger import tv_name


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the notify entities."""
    tvs = configured_tvs(entry)
    entities: list[NotifyEntity] = [
        TvNotifyEntity(entry, [tv], tv_name(hass, tv), tv) for tv in tvs
    ]
    if len(tvs) > 1:
        entities.append(TvNotifyEntity(entry, tvs, "All TVs", "all"))
    async_add_entities(entities)


class TvNotifyEntity(NotifyEntity):
    """Send to one TV, or to all of them that are on."""

    _attr_has_entity_name = True

    def __init__(self, entry: ConfigEntry, tvs: list[str], name: str, key: str) -> None:
        """Set up the entity."""
        self._tvs = tvs
        self._attr_name = name
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="TV Messages",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        """Send the message; raise if no TV got it (e.g. it's off)."""
        text = f"{title}: {message}" if title else message
        await async_send_or_raise(self.hass, self._tvs, text)
