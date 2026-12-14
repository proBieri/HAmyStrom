"""Diagnostics for the myStrom Switch integration."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from .coordinator import MyStromConfigEntry
from .mystrom_api import MyStromError

TO_REDACT = {CONF_HOST, "unique_id", "mac", "ip", "gw", "dns", "mask", "ssid", "title"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MyStromConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    runtime = entry.runtime_data
    try:
        info: dict[str, Any] | str = await runtime.api.get_info()
    except MyStromError as err:
        info = f"unavailable: {err}"
    coordinator = runtime.coordinator
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "device_info": async_redact_data(info, TO_REDACT) if isinstance(info, dict) else info,
        "last_report": coordinator.data,
        "last_update_success": coordinator.last_update_success,
        "update_interval_seconds": coordinator.update_interval.total_seconds()
        if coordinator.update_interval
        else None,
    }
