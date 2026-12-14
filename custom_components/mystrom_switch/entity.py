"""Base entity for the myStrom Switch integration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)


def device_unique_id(entry: ConfigEntry) -> str:
    """Return the stable id of the device: its MAC, else the entry id."""
    return entry.unique_id or entry.entry_id


class MyStromEntity(CoordinatorEntity[DataUpdateCoordinator]):
    """Common base for all entities of one myStrom device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        entry: ConfigEntry,
        device_info: DeviceInfo,
        key: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{device_unique_id(entry)}_{key}"
        self._attr_device_info = device_info
