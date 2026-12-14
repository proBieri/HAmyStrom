"""Platform for myStrom sensor integration."""
from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any, Self

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorExtraStoredData,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy, UnitOfPower, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import MyStromConfigEntry, scan_interval
from .entity import MyStromEntity

PARALLEL_UPDATES = 0

# Without the device's energy counter the energy is integrated from the power.
# Gaps longer than this many poll intervals (e.g. the device was offline) are
# then skipped: the power during the gap is unknown.
MAX_GAP_INTERVALS = 5

WS_PER_KWH = 3_600_000


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MyStromConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up myStrom sensors based on a config entry."""
    async_add_entities(
        [
            MyStromPowerSensor(entry),
            MyStromEnergySensor(entry),
            MyStromTemperatureSensor(entry),
        ]
    )


class MyStromPowerSensor(MyStromEntity, SensorEntity):
    """Current power. Named by its device class, so the name is translated."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, entry: MyStromConfigEntry) -> None:
        """Initialize the power sensor."""
        super().__init__(entry, "power")

    @property
    def native_value(self) -> float | None:
        """Return the current power consumption."""
        if self.coordinator.data:
            return self.coordinator.data.get("power")
        return None


class MyStromTemperatureSensor(MyStromEntity, SensorEntity):
    """Temperature. Named by its device class, so the name is translated."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, entry: MyStromConfigEntry) -> None:
        """Initialize the temperature sensor."""
        super().__init__(entry, "temperature")

    @property
    def native_value(self) -> float | None:
        """Return the current temperature."""
        if self.coordinator.data:
            return self.coordinator.data.get("temperature")
        return None


@dataclass
class EnergyExtraStoredData(SensorExtraStoredData):
    """The total plus the device counter it was last updated from."""

    boot_id: str | None
    energy_since_boot: float | None

    def as_dict(self) -> dict[str, Any]:
        """Return a dict representation."""
        data = super().as_dict()
        data["boot_id"] = self.boot_id
        data["energy_since_boot"] = self.energy_since_boot
        return data

    @classmethod
    def from_dict(cls, restored: dict[str, Any]) -> Self | None:
        """Initialize from a dict."""
        base = SensorExtraStoredData.from_dict(restored)
        if base is None:
            return None
        return cls(
            base.native_value,
            base.native_unit_of_measurement,
            restored.get("boot_id"),
            restored.get("energy_since_boot"),
        )


class MyStromEnergySensor(MyStromEntity, RestoreSensor):
    """Total energy, kept across restarts of Home Assistant and of the device.

    With firmware that reports ``energy_since_boot`` (Ws) and ``boot_id`` the
    total follows the device's own counter, so energy used while Home
    Assistant was down is counted too. Older firmware falls back to
    integrating the power readings over time.
    """

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_suggested_display_precision = 2

    def __init__(self, entry: MyStromConfigEntry) -> None:
        """Initialize the energy sensor."""
        super().__init__(entry, "energy")
        self._attr_native_value = 0.0
        self._max_gap = scan_interval(entry) * MAX_GAP_INTERVALS
        # Device counter
        self._boot_id: str | None = None
        self._energy_since_boot: float | None = None
        # Power integration fallback
        self._last_power: float | None = None
        self._last_time: float | None = None

    @property
    def extra_restore_state_data(self) -> EnergyExtraStoredData:
        """Store the total and the counter reading it belongs to."""
        return EnergyExtraStoredData(
            self.native_value,
            self.native_unit_of_measurement,
            self._boot_id,
            self._energy_since_boot,
        )

    async def async_added_to_hass(self) -> None:
        """Restore the total, then account for the current reading."""
        await super().async_added_to_hass()
        restored: Any = None
        if (extra := await self.async_get_last_extra_data()) is not None and (
            data := EnergyExtraStoredData.from_dict(extra.as_dict())
        ) is not None:
            restored = data.native_value
            self._boot_id = data.boot_id
            self._energy_since_boot = data.energy_since_boot
        elif (last_state := await self.async_get_last_state()) is not None:
            restored = last_state.state
        try:
            self._attr_native_value = float(restored)
        except (TypeError, ValueError):
            self._attr_native_value = 0.0
        self._take_sample()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Add the energy since the last reading, then write the state."""
        self._take_sample()
        super()._handle_coordinator_update()

    def _take_sample(self) -> None:
        """Add the energy used since the previous reading to the total."""
        if not self.coordinator.last_update_success or not self.coordinator.data:
            return
        data = self.coordinator.data
        counter = data.get("energy_since_boot")
        boot_id = data.get("boot_id")
        if counter is not None and boot_id is not None:
            self._add_from_counter(float(counter), str(boot_id))
        else:
            self._add_from_power(data.get("power"))

    def _add_from_counter(self, counter: float, boot_id: str) -> None:
        """Follow the device's energy counter (Ws since boot)."""
        if self._boot_id is None or self._energy_since_boot is None:
            delta = 0.0  # first reading: only the starting point
        elif boot_id != self._boot_id:
            delta = counter  # the device restarted: all of it is new
        elif counter >= self._energy_since_boot:
            delta = counter - self._energy_since_boot
        else:
            delta = 0.0  # counter went back within one boot: take it as new start
        self._attr_native_value += delta / WS_PER_KWH
        self._boot_id = boot_id
        self._energy_since_boot = counter

    def _add_from_power(self, power: float | None) -> None:
        """Integrate the power over the real time since the last reading.

        Energy (kWh) = average power (W) x time (h) / 1000
        """
        if power is None:
            return
        now = time.monotonic()
        if self._last_power is not None and self._last_time is not None:
            elapsed = now - self._last_time
            if 0 < elapsed <= self._max_gap:
                avg_power = (self._last_power + power) / 2
                self._attr_native_value += avg_power * elapsed / WS_PER_KWH
        self._last_power = float(power)
        self._last_time = now
