"""Config flow for myStrom Switch integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN, normalize_mac
from .coordinator import scan_interval
from .mystrom_api import MyStromAPI, MyStromError

_LOGGER = logging.getLogger(__name__)

DEFAULT_NAME = "myStrom Switch"

SCAN_INTERVAL_VALIDATOR = vol.All(vol.Coerce(int), vol.Range(min=5, max=300))

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): (
            SCAN_INTERVAL_VALIDATOR
        ),
    }
)

STEP_NAME_DATA_SCHEMA = vol.Schema(
    {vol.Optional(CONF_NAME, default=DEFAULT_NAME): str}
)


class CannotConnect(Exception):
    """Error to indicate we cannot connect."""


async def async_get_device_id(hass: HomeAssistant, host: str) -> str:
    """Check that a myStrom device answers at host and return its unique id.

    The unique id is the MAC; if /info does not give one, it falls back to
    an id derived from the host.
    """
    api = MyStromAPI(host, async_get_clientsession(hass))
    if not await api.test_connection():
        raise CannotConnect
    try:
        info = await api.get_info()
    except MyStromError:
        info = {}
    return normalize_mac(info.get("mac")) or host.replace(".", "_")


class MyStromConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for myStrom Switch."""

    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._data: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> MyStromOptionsFlow:
        """Return the options flow."""
        return MyStromOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the host and the poll interval."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                device_id = await async_get_device_id(self.hass, user_input[CONF_HOST])
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_configured()
                self._data = dict(user_input)
                return await self.async_step_name()

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA, user_input
            ),
            errors=errors,
        )

    async def async_step_name(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the device name."""
        if user_input is not None:
            return self._create_entry(user_input.get(CONF_NAME))

        return self.async_show_form(step_id="name", data_schema=STEP_NAME_DATA_SCHEMA)

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """Handle zeroconf discovery."""
        host = str(discovery_info.host)
        try:
            device_id = await async_get_device_id(self.hass, host)
        except CannotConnect:
            return self.async_abort(reason="cannot_connect")
        await self.async_set_unique_id(device_id)
        return await self._async_handle_discovery(host)

    async def async_step_dhcp(
        self, discovery_info: DhcpServiceInfo
    ) -> ConfigFlowResult:
        """Handle dhcp discovery."""
        host = discovery_info.ip
        device_id = normalize_mac(discovery_info.macaddress) or discovery_info.macaddress
        # A known device at a new address: store the new address and reload,
        # before talking to the device.
        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})

        api = MyStromAPI(host, async_get_clientsession(self.hass))
        if not await api.test_connection():
            return self.async_abort(reason="cannot_connect")
        return await self._async_handle_discovery(host)

    async def _async_handle_discovery(self, host: str) -> ConfigFlowResult:
        """Update a known device's address, or offer to add a new one.

        The caller has set the unique id.
        """
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})
        self._async_abort_entries_match({CONF_HOST: host})

        self._data = {CONF_HOST: host, CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL}
        self.context["title_placeholders"] = {"host": host}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm a discovered device and ask for its name."""
        if user_input is not None:
            return self._create_entry(user_input.get(CONF_NAME))

        return self.async_show_form(
            step_id="discovery_confirm",
            data_schema=STEP_NAME_DATA_SCHEMA,
            description_placeholders={"host": self._data[CONF_HOST]},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address of a device."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST]
            try:
                device_id = await async_get_device_id(self.hass, host)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_HOST: host}
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_HOST): str}),
                user_input or {CONF_HOST: entry.data[CONF_HOST]},
            ),
            errors=errors,
        )

    def _create_entry(self, name: str | None) -> ConfigFlowResult:
        """Create the entry with the collected data and the given name."""
        name = (name or "").strip() or DEFAULT_NAME
        return self.async_create_entry(title=name, data={**self._data, CONF_NAME: name})


class MyStromOptionsFlow(OptionsFlowWithReload):
    """Change the poll interval; the entry reloads on save."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL, default=scan_interval(self.config_entry)
                    ): SCAN_INTERVAL_VALIDATOR
                }
            ),
        )
