"""Fixtures for the myStrom Switch tests."""
from __future__ import annotations

from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.mystrom_switch.const import DOMAIN

pytest_plugins = "pytest_homeassistant_custom_component"

MAC = "64B473AABBCC"
HOST = "10.0.0.5"
INFO = {"mac": MAC, "version": "4.0.14", "type": 106, "ip": HOST, "ssid": "home"}
REPORT = {
    "power": 100.0,
    "relay": True,
    "temperature": 21.5,
    "energy_since_boot": 7_200_000.0,
    "boot_id": "AAAA0001",
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load the custom integration in every test."""
    yield


@pytest.fixture
def mock_api() -> Generator[dict[str, AsyncMock]]:
    """Patch every request the client makes to a device."""
    api = "custom_components.mystrom_switch.mystrom_api.MyStromAPI"
    mocks = {
        "get_state": AsyncMock(return_value=dict(REPORT)),
        "get_info": AsyncMock(return_value=dict(INFO)),
        "turn_on": AsyncMock(),
        "turn_off": AsyncMock(),
        "toggle": AsyncMock(),
    }
    with patch.multiple(api, **mocks):
        yield mocks


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """A config entry as the current version creates it."""
    return MockConfigEntry(
        domain=DOMAIN,
        version=1,
        minor_version=2,
        unique_id=MAC,
        title="Kaffee",
        data={"host": HOST, "name": "Kaffee", "scan_interval": 10},
    )


async def setup_entry(hass, entry: MockConfigEntry) -> None:
    """Add and set up a config entry."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
