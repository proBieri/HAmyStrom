"""The myStrom Switch integration."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN, normalize_mac
from .entity import device_unique_id
from .mystrom_api import MyStromAPI

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SWITCH, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up myStrom Switch from a config entry."""
    host = entry.data[CONF_HOST]
    scan_interval = entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

    session = async_get_clientsession(hass)
    api = MyStromAPI(host, session)

    async def async_update_data():
        """Fetch data from API."""
        try:
            return await api.get_state()
        except Exception as err:
            raise UpdateFailed(f"Error communicating with API: {err}") from err

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        config_entry=entry,
        name=f"myStrom Switch {host}",
        update_method=async_update_data,
        update_interval=timedelta(seconds=scan_interval),
    )

    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "coordinator": coordinator,
        "api": api,
        "device_info": await _async_device_info(api, entry),
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def _async_device_info(api: MyStromAPI, entry: ConfigEntry) -> DeviceInfo:
    """Build the device info, with MAC and firmware when the device reports them."""
    info: dict = {}
    try:
        info = await api.get_info()
    except Exception:  # noqa: BLE001 - device info is optional
        _LOGGER.debug("Could not read /info from %s", entry.data[CONF_HOST])

    device_info = DeviceInfo(
        identifiers={(DOMAIN, device_unique_id(entry))},
        name=entry.data.get(CONF_NAME) or entry.title or "myStrom Switch",
        manufacturer="myStrom",
        model="WiFi Switch",
        configuration_url=f"http://{entry.data[CONF_HOST]}",
    )
    if mac := normalize_mac(info.get("mac")) or normalize_mac(entry.unique_id):
        device_info["connections"] = {(dr.CONNECTION_NETWORK_MAC, dr.format_mac(mac))}
    if version := info.get("version"):
        device_info["sw_version"] = str(version)
    return device_info


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate an old config entry."""
    if entry.version > 1:
        return False

    if entry.minor_version < 2:
        # 1.1 -> 1.2: normalize the MAC in the entry's unique id and base the
        # entity unique ids and the device identifier on it instead of the
        # entry id, so they survive removing and re-adding the device.
        new_unique_id = normalize_mac(entry.unique_id) or entry.unique_id
        if new_unique_id != entry.unique_id:
            hass.config_entries.async_update_entry(entry, unique_id=new_unique_id)

        base = device_unique_id(entry)
        if base != entry.entry_id:
            old_prefix = f"{entry.entry_id}_"

            @callback
            def _migrate_unique_id(entity: er.RegistryEntry) -> dict | None:
                if entity.unique_id.startswith(old_prefix):
                    key = entity.unique_id[len(old_prefix):]
                    return {"new_unique_id": f"{base}_{key}"}
                return None

            await er.async_migrate_entries(hass, entry.entry_id, _migrate_unique_id)

            dev_reg = dr.async_get(hass)
            if device := dev_reg.async_get_device(
                identifiers={(DOMAIN, entry.entry_id)}
            ):
                dev_reg.async_update_device(
                    device.id, new_identifiers={(DOMAIN, base)}
                )

        hass.config_entries.async_update_entry(entry, minor_version=2)
        _LOGGER.debug("Migrated %s to version 1.2", entry.title)

    return True
