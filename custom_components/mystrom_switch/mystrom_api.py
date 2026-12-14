"""API client for myStrom devices."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=10)


class MyStromError(Exception):
    """Error talking to a myStrom device."""


class MyStromAPI:
    """Class to communicate with myStrom WiFi Switch via REST API."""

    def __init__(self, host: str, session: aiohttp.ClientSession) -> None:
        """Initialize the API client."""
        self.host = host
        self.session = session
        self._base_url = f"http://{host}"

    async def _get(self, path: str, params: dict[str, str] | None = None) -> Any:
        """GET a path and return its JSON, or raise MyStromError.

        Failures are logged at debug level only: the coordinator already
        reports once when a device becomes unavailable and when it is back.
        """
        try:
            async with self.session.get(
                f"{self._base_url}{path}", params=params, timeout=TIMEOUT
            ) as response:
                response.raise_for_status()
                return await response.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            _LOGGER.debug("Request %s to %s failed: %r", path, self.host, err)
            raise MyStromError(f"{path} on {self.host} failed: {err!r}") from err

    async def get_state(self) -> dict[str, Any]:
        """Get the current state of the device.

        Returns a dict with:
        - power: current power in W, or None
        - relay: relay state (True/False)
        - temperature: temperature in °C, or None
        - energy_since_boot: energy in Ws since the device booted, or None
          (firmware without the counter)
        - boot_id: id of the current boot, or None
        """
        data = await self._get("/report")
        return {
            "power": data.get("power"),
            "relay": bool(data.get("relay", False)),
            "temperature": data.get("temperature"),
            "energy_since_boot": data.get("energy_since_boot"),
            "boot_id": data.get("boot_id"),
        }

    async def get_info(self) -> dict[str, Any]:
        """Get device information (MAC, firmware version, type, network)."""
        return await self._get("/info")

    async def turn_on(self) -> None:
        """Turn on the switch."""
        await self._get("/relay", {"state": "1"})

    async def turn_off(self) -> None:
        """Turn off the switch."""
        await self._get("/relay", {"state": "0"})

    async def toggle(self) -> None:
        """Toggle the switch."""
        await self._get("/toggle")

    async def test_connection(self) -> bool:
        """Test if the device is reachable."""
        try:
            await self.get_state()
        except MyStromError:
            return False
        return True
