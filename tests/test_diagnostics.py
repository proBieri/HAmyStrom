"""Tests for diagnostics."""
from __future__ import annotations

from custom_components.mystrom_switch.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import HOST, MAC, setup_entry


async def test_diagnostics_redacts(hass, mock_api, config_entry):
    """Diagnostics hold info and report, without addresses."""
    await setup_entry(hass, config_entry)
    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diag["device_info"]["version"] == "4.0.14"
    assert diag["last_report"]["power"] == 100.0
    text = str(diag)
    assert HOST not in text
    assert MAC not in text
    assert "'home'" not in text
