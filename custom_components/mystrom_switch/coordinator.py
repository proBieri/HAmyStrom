"""Data coordinator and runtime data for the myStrom Switch integration."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
from .mystrom_api import MyStromAPI, MyStromError

_LOGGER = logging.getLogger(__name__)


@dataclass
class MyStromData:
    """What a loaded config entry holds at runtime."""

    coordinator: MyStromCoordinator
    api: MyStromAPI
    device_info: DeviceInfo


type MyStromConfigEntry = ConfigEntry[MyStromData]


def scan_interval(entry: ConfigEntry) -> int:
    """Return the poll interval: from the options, else from setup."""
    return int(
        entry.options.get(
            CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
    )


class MyStromCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls /report of one myStrom device."""

    config_entry: MyStromConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: MyStromConfigEntry, api: MyStromAPI
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"myStrom Switch {entry.data[CONF_HOST]}",
            update_interval=timedelta(seconds=scan_interval(entry)),
        )
        self.api = api

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch the current state."""
        try:
            return await self.api.get_state()
        except MyStromError as err:
            raise UpdateFailed(f"Error communicating with {self.api.host}: {err}") from err
