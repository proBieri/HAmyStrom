"""Config flow for myStrom Switch integration."""
from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN, normalize_mac
from .mystrom_api import MyStromAPI

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
            vol.Coerce(int), vol.Range(min=5, max=300)
        ),
    }
)


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Validate the user input allows us to connect.

    Data has the keys from STEP_USER_DATA_SCHEMA with values provided by the user.
    """
    session = async_get_clientsession(hass)
    api = MyStromAPI(data[CONF_HOST], session)

    if not await api.test_connection():
        raise CannotConnect

    # Get device info for unique ID
    try:
        info = await api.get_info()
        mac = normalize_mac(info.get("mac")) or data[CONF_HOST].replace(".", "_")
    except Exception:
        # Fallback if info endpoint doesn't work
        mac = data[CONF_HOST].replace(".", "_")

    return {"title": "myStrom Switch", "mac": mac}


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for myStrom Switch."""

    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._discovered_host: str | None = None
        self._discovered_mac: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                info = await validate_input(self.hass, user_input)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                # Set unique ID to prevent duplicate entries
                await self.async_set_unique_id(info["mac"])
                self._abort_if_unique_id_configured()

                # Store data for next step
                self._discovered_host = user_input[CONF_HOST]
                self._discovered_mac = info["mac"]

                # Store config data for name step
                self.context["user_input"] = user_input

                return await self.async_step_name()

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    async def async_step_name(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the name step."""
        if user_input is not None:
            # Combine data from both steps
            config_data = self.context["user_input"]
            config_data[CONF_NAME] = user_input[CONF_NAME]

            title = user_input[CONF_NAME] if user_input[CONF_NAME] else "myStrom Switch"

            return self.async_create_entry(title=title, data=config_data)

        # Default name suggestion
        suggested_name = f"myStrom Switch"

        return self.async_show_form(
            step_id="name",
            data_schema=vol.Schema({
                vol.Optional(CONF_NAME, default=suggested_name): str,
            }),
        )

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """Handle zeroconf discovery."""
        host = discovery_info.host

        # Try to get MAC address from device info
        session = async_get_clientsession(self.hass)
        api = MyStromAPI(host, session)

        try:
            info = await api.get_info()
            mac = normalize_mac(info.get("mac")) or host.replace(".", "_")
        except Exception:
            mac = host.replace(".", "_")

        # Set unique ID to prevent duplicate entries
        await self.async_set_unique_id(mac)
        self._abort_if_unique_id_configured()

        # Store the discovered host for confirmation step
        self.context["title_placeholders"] = {"host": host}

        return await self.async_step_discovery_confirm()

    async def async_step_dhcp(
        self, discovery_info: DhcpServiceInfo
    ) -> ConfigFlowResult:
        """Handle dhcp discovery."""
        host = discovery_info.ip
        mac = normalize_mac(discovery_info.macaddress) or discovery_info.macaddress

        # Set unique ID to prevent duplicate entries
        await self.async_set_unique_id(mac)
        self._abort_if_unique_id_configured()

        # Verify it's a myStrom device by testing connection
        session = async_get_clientsession(self.hass)
        api = MyStromAPI(host, session)

        if not await api.test_connection():
            return self.async_abort(reason="cannot_connect")

        # Store the discovered host for confirmation step
        self.context["title_placeholders"] = {"host": host}

        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm discovery."""
        if user_input is not None:
            host = self.context["title_placeholders"]["host"]
            return self.async_create_entry(
                title="myStrom Switch",
                data={CONF_HOST: host, CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL},
            )

        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders=self.context["title_placeholders"],
        )


class CannotConnect(Exception):
    """Error to indicate we cannot connect."""
