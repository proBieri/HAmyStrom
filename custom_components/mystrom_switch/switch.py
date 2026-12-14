"""Platform for myStrom switch integration."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import MyStromEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up myStrom switch based on a config entry."""
    data = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [MyStromSwitch(data["coordinator"], data["api"], entry, data["device_info"])]
    )


class MyStromSwitch(MyStromEntity, SwitchEntity):
    """Representation of a myStrom WiFi Switch."""

    _attr_name = None

    def __init__(self, coordinator, api, entry: ConfigEntry, device_info) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, entry, device_info, "switch")
        self._api = api

    @property
    def is_on(self) -> bool:
        """Return true if switch is on."""
        if self.coordinator.data:
            return self.coordinator.data.get("relay", False)
        return False

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        if await self._api.turn_on():
            await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        if await self._api.turn_off():
            await self.coordinator.async_request_refresh()

    async def async_toggle(self, **kwargs: Any) -> None:
        """Toggle the switch."""
        if await self._api.toggle():
            await self.coordinator.async_request_refresh()
