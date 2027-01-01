"""Binary sensor platform for Passable Smart Energy Engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME
from .coordinator import PassableEnergyCoordinator


@dataclass(frozen=True, kw_only=True)
class EnergyBinarySensorDescription(BinarySensorEntityDescription):
    """Describes a Passable Smart Energy Engine binary sensor."""

    value_fn: Callable[[dict[str, Any]], bool]


BINARY_SENSORS: tuple[EnergyBinarySensorDescription, ...] = (
    EnergyBinarySensorDescription(
        key="optimal_window_active",
        name="Optimal Solar Window Active",
        icon="mdi:sun-clock",
        value_fn=lambda d: bool(d["forecast"]["window_active"]),
    ),
    EnergyBinarySensorDescription(
        key="vpp_event_active",
        name="VPP Event Active",
        icon="mdi:transmission-tower-export",
        value_fn=lambda d: bool(d["vpp_event_active"]),
    ),
    EnergyBinarySensorDescription(
        key="ev_charging_active",
        name="EV Charging Active",
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        icon="mdi:ev-station",
        value_fn=lambda d: bool(d["ev_charging_active"]),
    ),
    EnergyBinarySensorDescription(
        key="ev_charging_on_peak_warning",
        name="EV Charging On-Peak Warning",
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:cash-minus",
        value_fn=lambda d: bool(d["ev_charging_on_peak_warning"]),
    ),
    EnergyBinarySensorDescription(
        key="surplus_sufficient_laundry",
        name="Solar Surplus Sufficient - Laundry Pair",
        icon="mdi:check-circle-outline",
        value_fn=lambda d: int(d["forecast"]["possible_laundry_loads"]) > 0,
    ),
    EnergyBinarySensorDescription(
        key="surplus_sufficient_dishwasher",
        name="Solar Surplus Sufficient - Dishwasher",
        icon="mdi:check-circle-outline",
        value_fn=lambda d: int(d["forecast"]["possible_dishwasher_loads"]) > 0,
    ),
    EnergyBinarySensorDescription(
        key="grid_online",
        name="Grid Online",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        icon="mdi:transmission-tower",
        value_fn=lambda d: bool(d["telemetry"]["grid_online"]),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Passable Smart Energy Engine binary sensors."""
    coord: PassableEnergyCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        PassableEnergyBinarySensor(coord, entry, desc) for desc in BINARY_SENSORS
    )


class PassableEnergyBinarySensor(
    CoordinatorEntity[PassableEnergyCoordinator], BinarySensorEntity
):
    """Representation of a Passable Smart Energy Engine binary sensor."""

    _attr_has_entity_name = True
    entity_description: EnergyBinarySensorDescription

    def __init__(
        self,
        coordinator: PassableEnergyCoordinator,
        entry: ConfigEntry,
        description: EnergyBinarySensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=NAME,
            manufacturer="Passable",
            model="Smart Energy Engine",
        )

    @property
    def is_on(self) -> bool:
        if not self.coordinator.data:
            return False
        return self.entity_description.value_fn(self.coordinator.data)
