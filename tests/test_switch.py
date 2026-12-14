"""Tests for the switch."""
from __future__ import annotations

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.mystrom_switch.mystrom_api import MyStromError

from .conftest import setup_entry

SWITCH = "switch.kaffee"


async def test_switch_state_and_commands(hass, mock_api, config_entry):
    """The switch follows the relay and sends commands."""
    await setup_entry(hass, config_entry)
    state = hass.states.get(SWITCH)
    assert state.state == "on"
    assert "power" not in state.attributes

    for service, call in (("turn_off", "turn_off"), ("turn_on", "turn_on"), ("toggle", "toggle")):
        await hass.services.async_call("switch", service, {"entity_id": SWITCH}, blocking=True)
        mock_api[call].assert_awaited_once()


async def test_command_failure_raises(hass, mock_api, config_entry):
    """A failed command is reported to the user."""
    await setup_entry(hass, config_entry)
    mock_api["turn_off"].side_effect = MyStromError("down")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("switch", "turn_off", {"entity_id": SWITCH}, blocking=True)
