"""Platform for myStrom switch integration."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import MyStromConfigEntry
from .entity import MyStromEntity
from .mystrom_api import MyStromError

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MyStromConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up myStrom switch based on a config entry."""
    async_add_entities([MyStromSwitch(entry)])


class MyStromSwitch(MyStromEntity, SwitchEntity):
    """Representation of a myStrom WiFi Switch."""

    _attr_name = None

    def __init__(self, entry: MyStromConfigEntry) -> None:
        """Initialize the switch."""
        super().__init__(entry, "switch")
        self._api = entry.runtime_data.api

    @property
    def is_on(self) -> bool | None:
        """Return true if switch is on."""
        if self.coordinator.data:
            return self.coordinator.data.get("relay")
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        await self._send(self._api.turn_on)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        await self._send(self._api.turn_off)

    async def async_toggle(self, **kwargs: Any) -> None:
        """Toggle the switch."""
        await self._send(self._api.toggle)

    async def _send(self, command) -> None:
        """Send a command, then refresh the state."""
        try:
            await command()
        except MyStromError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"host": self._api.host},
            ) from err
        await self.coordinator.async_request_refresh()
