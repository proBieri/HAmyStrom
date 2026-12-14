"""Tests for the sensors, in particular the energy total."""
from __future__ import annotations

from unittest.mock import patch

from homeassistant.core import State
from pytest_homeassistant_custom_component.common import (
    mock_restore_cache,
    mock_restore_cache_with_extra_data,
)

from custom_components.mystrom_switch.mystrom_api import MyStromError

from .conftest import REPORT, setup_entry

ENERGY = "sensor.kaffee_energy"
WS_PER_KWH = 3_600_000


def energy(hass) -> float:
    return float(hass.states.get(ENERGY).state)


async def push(hass, entry, **report) -> None:
    """Deliver a new /report to the entities."""
    entry.runtime_data.coordinator.async_set_updated_data({**REPORT, **report})
    await hass.async_block_till_done()


async def test_power_and_temperature(hass, mock_api, config_entry):
    """Power and temperature follow the report; names come from the device class."""
    await setup_entry(hass, config_entry)
    assert hass.states.get("sensor.kaffee_power").state == "100.0"
    assert hass.states.get("sensor.kaffee_temperature").state == "21.5"
    assert hass.states.get("sensor.kaffee_power").name == "Kaffee Power"


async def test_missing_values_are_unknown(hass, mock_api, config_entry):
    """A value the device does not report is unknown, not 0."""
    mock_api["get_state"].return_value = {**REPORT, "power": None, "temperature": None}
    await setup_entry(hass, config_entry)
    assert hass.states.get("sensor.kaffee_power").state == "unknown"
    assert hass.states.get("sensor.kaffee_temperature").state == "unknown"


async def test_energy_follows_device_counter(hass, mock_api, config_entry):
    """The total grows with energy_since_boot and survives a device reboot."""
    await setup_entry(hass, config_entry)
    assert energy(hass) == 0.0  # first reading is only the starting point

    await push(hass, config_entry, energy_since_boot=7_200_000.0 + 0.5 * WS_PER_KWH)
    assert energy(hass) == 0.5

    # device reboots: the new counter counts in full
    await push(hass, config_entry, boot_id="AAAA0002", energy_since_boot=0.25 * WS_PER_KWH)
    assert energy(hass) == 0.75

    # counter going back within one boot: new start, nothing subtracted
    await push(hass, config_entry, boot_id="AAAA0002", energy_since_boot=0.0)
    assert energy(hass) == 0.75
    await push(hass, config_entry, boot_id="AAAA0002", energy_since_boot=0.25 * WS_PER_KWH)
    assert energy(hass) == 1.0


async def test_energy_counts_while_ha_was_down(hass, mock_api, config_entry):
    """After a restart the energy used meanwhile (same boot) is added."""
    mock_restore_cache_with_extra_data(hass, [(
        State(ENERGY, "12.5"),
        {"native_value": 12.5, "native_unit_of_measurement": "kWh",
         "boot_id": "AAAA0001", "energy_since_boot": 7_200_000.0 - WS_PER_KWH},
    )])
    await setup_entry(hass, config_entry)
    assert energy(hass) == 13.5


async def test_energy_device_rebooted_while_ha_was_down(hass, mock_api, config_entry):
    """A reboot during the downtime adds the new counter in full."""
    mock_restore_cache_with_extra_data(hass, [(
        State(ENERGY, "12.5"),
        {"native_value": 12.5, "native_unit_of_measurement": "kWh",
         "boot_id": "OLD", "energy_since_boot": 99_000_000.0},
    )])
    await setup_entry(hass, config_entry)
    assert energy(hass) == 14.5  # 7.2 MWs = 2 kWh since the new boot


async def test_energy_restored_from_plain_state(hass, mock_api, config_entry):
    """A state without extra data (old version) restores the total only."""
    mock_restore_cache(hass, [State(ENERGY, "3.25")])
    await setup_entry(hass, config_entry)
    assert energy(hass) == 3.25
    await push(hass, config_entry, energy_since_boot=7_200_000.0 + 0.25 * WS_PER_KWH)
    assert energy(hass) == 3.5


async def test_energy_from_power_without_counter(hass, mock_api, config_entry):
    """Old firmware: integrate power over real time and skip long gaps."""
    old_report = {**REPORT, "energy_since_boot": None, "boot_id": None}
    mock_api["get_state"].return_value = old_report
    now = [1000.0]
    with patch("custom_components.mystrom_switch.sensor.time.monotonic", lambda: now[0]):
        await setup_entry(hass, config_entry)
        assert energy(hass) == 0.0
        now[0] += 36  # 36 s at 100 W = 0.001 kWh
        await push(hass, config_entry, energy_since_boot=None, boot_id=None)
        assert abs(energy(hass) - 0.001) < 1e-12
        now[0] += 3600  # offline gap: not integrated
        await push(hass, config_entry, energy_since_boot=None, boot_id=None)
        assert abs(energy(hass) - 0.001) < 1e-12


async def test_unavailable_when_device_offline(hass, mock_api, config_entry):
    """Entities become unavailable when polling fails."""
    await setup_entry(hass, config_entry)
    mock_api["get_state"].side_effect = MyStromError("down")
    await config_entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kaffee_power").state == "unavailable"
    assert hass.states.get(ENERGY).state == "unavailable"
