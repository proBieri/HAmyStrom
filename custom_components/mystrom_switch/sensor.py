"""Platform for myStrom sensor integration."""
from __future__ import annotations

import time

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy, UnitOfPower, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN
from .entity import MyStromEntity

# Gaps longer than this many update intervals (e.g. the device was offline)
# are not integrated: the power during the gap is unknown.
MAX_GAP_INTERVALS = 5


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up myStrom sensors based on a config entry."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    device_info = data["device_info"]
    scan_interval = entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

    async_add_entities(
        [
            MyStromPowerSensor(coordinator, entry, device_info),
            MyStromEnergySensor(coordinator, entry, device_info, scan_interval),
            MyStromTemperatureSensor(coordinator, entry, device_info),
        ]
    )


class MyStromPowerSensor(MyStromEntity, SensorEntity):
    """Representation of myStrom power consumption sensor."""

    _attr_name = "Power"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator, entry: ConfigEntry, device_info) -> None:
        """Initialize the power sensor."""
        super().__init__(coordinator, entry, device_info, "power")

    @property
    def native_value(self) -> float | None:
        """Return the current power consumption."""
        if self.coordinator.data:
            return self.coordinator.data.get("power", 0.0)
        return None


class MyStromEnergySensor(MyStromEntity, RestoreSensor):
    """Energy consumption, integrated from the power readings.

    The total is restored after a restart of Home Assistant.
    """

    _attr_name = "Energy"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_suggested_display_precision = 2

    def __init__(
        self, coordinator, entry: ConfigEntry, device_info, scan_interval: int
    ) -> None:
        """Initialize the energy sensor."""
        super().__init__(coordinator, entry, device_info, "energy")
        self._attr_native_value = 0.0
        self._max_gap = scan_interval * MAX_GAP_INTERVALS
        self._last_power: float | None = None
        self._last_time: float | None = None

    async def async_added_to_hass(self) -> None:
        """Restore the total and take the current reading as starting point."""
        await super().async_added_to_hass()
        restored = None
        if (last := await self.async_get_last_sensor_data()) is not None:
            restored = last.native_value
        elif (last_state := await self.async_get_last_state()) is not None:
            restored = last_state.state
        try:
            self._attr_native_value = float(restored)
        except (TypeError, ValueError):
            self._attr_native_value = 0.0
        self._take_sample(integrate=False)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Add the energy since the last reading, then write the state."""
        self._take_sample(integrate=True)
        super()._handle_coordinator_update()

    def _take_sample(self, integrate: bool) -> None:
        """Read the power and integrate it over the real time since the last one.

        Energy (kWh) = average power (W) x time (h) / 1000
        """
        if not self.coordinator.last_update_success or not self.coordinator.data:
            return
        power = float(self.coordinator.data.get("power", 0.0))
        now = time.monotonic()
        if integrate and self._last_power is not None and self._last_time is not None:
            elapsed = now - self._last_time
            if 0 < elapsed <= self._max_gap:
                avg_power = (self._last_power + power) / 2
                self._attr_native_value += avg_power * elapsed / 3600 / 1000
        self._last_power = power
        self._last_time = now


class MyStromTemperatureSensor(MyStromEntity, SensorEntity):
    """Representation of myStrom temperature sensor."""

    _attr_name = "Temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator, entry: ConfigEntry, device_info) -> None:
        """Initialize the temperature sensor."""
        super().__init__(coordinator, entry, device_info, "temperature")

    @property
    def native_value(self) -> float | None:
        """Return the current temperature."""
        if self.coordinator.data:
            return self.coordinator.data.get("temperature", 0.0)
        return None
