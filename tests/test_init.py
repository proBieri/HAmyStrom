"""Tests for setup, device info and migration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.mystrom_switch.const import DOMAIN
from custom_components.mystrom_switch.mystrom_api import MyStromError

from .conftest import HOST, MAC, setup_entry

def get_device(hass, entry) -> dr.DeviceEntry:
    """Return the single device of a config entry."""
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert device.identifiers == {(DOMAIN, MAC)}
    return device


KEYS = [("switch", "switch"), ("power", "sensor"), ("energy", "sensor"), ("temperature", "sensor")]


async def test_setup_and_device_info(hass, mock_api, config_entry):
    """The device carries MAC, firmware and type."""
    await setup_entry(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED

    device = get_device(hass, config_entry)
    assert device.name == "Kaffee"
    assert (dr.CONNECTION_NETWORK_MAC, "64:b4:73:aa:bb:cc") in device.connections
    assert device.sw_version == "4.0.14"
    assert device.model_id == "106"
    assert device.configuration_url == f"http://{HOST}"

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_retries_when_unreachable(hass, mock_api, config_entry):
    """An unreachable device makes setup retry later."""
    mock_api["get_state"].side_effect = MyStromError("down")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_without_info(hass, mock_api, config_entry):
    """Without /info the MAC comes from the entry's unique id."""
    mock_api["get_info"].side_effect = MyStromError("no info")
    await setup_entry(hass, config_entry)
    device = get_device(hass, config_entry)
    assert (dr.CONNECTION_NETWORK_MAC, "64:b4:73:aa:bb:cc") in device.connections
    assert device.sw_version is None


async def test_migration_keeps_entities_and_device(hass, mock_api):
    """1.1 -> 1.2 moves unique ids to the MAC and keeps entity ids and the device."""
    entry = MockConfigEntry(
        domain=DOMAIN, version=1, minor_version=1, unique_id="64:b4:73:aa:bb:cc",
        data={"host": HOST, "name": "Kaffee", "scan_interval": 10}, title="Kaffee",
    )
    entry.add_to_hass(hass)
    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    old_device = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, entry.entry_id)}, name="Kaffee"
    )
    for key, platform in KEYS:
        ent_reg.async_get_or_create(
            platform, DOMAIN, f"{entry.entry_id}_{key}", config_entry=entry,
            device_id=old_device.id, suggested_object_id=f"kaffee_{key}",
        )

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.minor_version == 2
    assert entry.unique_id == MAC
    for key, platform in KEYS:
        entity_id = ent_reg.async_get_entity_id(platform, DOMAIN, f"{MAC}_{key}")
        assert entity_id == f"{platform}.kaffee_{key}"
        assert ent_reg.async_get(entity_id).device_id == old_device.id
    assert dr.async_entries_for_config_entry(dev_reg, entry.entry_id) == [
        dev_reg.async_get(old_device.id)
    ]
    assert dev_reg.async_get(old_device.id).identifiers == {(DOMAIN, MAC)}


async def test_migration_without_unique_id(hass, mock_api):
    """An entry without unique id keeps its entry-id based unique ids."""
    entry = MockConfigEntry(
        domain=DOMAIN, version=1, minor_version=1, unique_id=None,
        data={"host": HOST, "name": "Kaffee"}, title="Kaffee",
    )
    await setup_entry(hass, entry)
    assert entry.minor_version == 2
    ent_reg = er.async_get(hass)
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_energy")


async def test_options_change_poll_interval(hass, mock_api, config_entry):
    """Saving the options reloads the entry with the new interval."""
    await setup_entry(hass, config_entry)
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"scan_interval": 30}
    )
    await hass.async_block_till_done()
    assert config_entry.options == {"scan_interval": 30}
    coordinator = config_entry.runtime_data.coordinator
    assert coordinator.update_interval.total_seconds() == 30
