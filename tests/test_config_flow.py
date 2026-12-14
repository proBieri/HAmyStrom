"""Tests for the config flow."""
from __future__ import annotations

from ipaddress import ip_address

from homeassistant.config_entries import SOURCE_DHCP, SOURCE_USER, SOURCE_ZEROCONF
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from custom_components.mystrom_switch.const import DOMAIN
from custom_components.mystrom_switch.mystrom_api import MyStromError

from .conftest import HOST, MAC, setup_entry

NEW_HOST = "10.0.0.99"


def zeroconf_info(host: str) -> ZeroconfServiceInfo:
    return ZeroconfServiceInfo(
        ip_address=ip_address(host), ip_addresses=[ip_address(host)], port=80,
        hostname="mystrom-switch-aabbcc.local.", type="_hap._tcp.local.",
        name="mystrom-switch-aabbcc._hap._tcp.local.", properties={},
    )


def dhcp_info(host: str) -> DhcpServiceInfo:
    return DhcpServiceInfo(ip=host, hostname="mystrom-switch-aabbcc", macaddress="64b473aabbcc")


async def test_user_flow(hass, mock_api):
    """Host, then name, creates the entry with the MAC as unique id."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": HOST, "scan_interval": 15}
    )
    assert result["step_id"] == "name"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"name": "Kaffee"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kaffee"
    assert result["data"] == {"host": HOST, "scan_interval": 15, "name": "Kaffee"}
    assert result["result"].unique_id == MAC


async def test_user_flow_cannot_connect(hass, mock_api):
    """An unreachable host shows an error and lets the user retry."""
    mock_api["get_state"].side_effect = MyStromError("down")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": HOST})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_already_configured(hass, mock_api, config_entry):
    """The same device cannot be added twice."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": HOST})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_zeroconf_asks_for_name(hass, mock_api):
    """A discovered device is confirmed with a name."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=zeroconf_info(HOST)
    )
    assert result["step_id"] == "discovery_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"name": "Heizung"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Heizung"
    assert result["data"]["host"] == HOST
    assert result["result"].unique_id == MAC


async def test_dhcp_new_device(hass, mock_api):
    """DHCP discovery of a new device offers to add it."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=dhcp_info(HOST)
    )
    assert result["step_id"] == "discovery_confirm"


async def test_dhcp_updates_address(hass, mock_api, config_entry):
    """A known device at a new address gets the new address."""
    await setup_entry(hass, config_entry)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=dhcp_info(NEW_HOST)
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert config_entry.data["host"] == NEW_HOST


async def test_zeroconf_updates_address(hass, mock_api, config_entry):
    """Zeroconf also updates the address of a known device."""
    await setup_entry(hass, config_entry)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=zeroconf_info(NEW_HOST)
    )
    await hass.async_block_till_done()
    assert result["reason"] == "already_configured"
    assert config_entry.data["host"] == NEW_HOST


async def test_reconfigure(hass, mock_api, config_entry):
    """Reconfigure changes the address of the same device."""
    await setup_entry(hass, config_entry)
    result = await config_entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": NEW_HOST})
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data["host"] == NEW_HOST


async def test_reconfigure_other_device(hass, mock_api, config_entry):
    """Reconfigure refuses an address where another device answers."""
    await setup_entry(hass, config_entry)
    mock_api["get_info"].return_value = {"mac": "112233445566"}
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": NEW_HOST})
    assert result["reason"] == "unique_id_mismatch"
    assert config_entry.data["host"] == HOST
