"""Number platform for persistent editable tariff & efficiency settings."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, NAME
from .coordinator import PassableEnergyCoordinator


@dataclass(frozen=True, kw_only=True)
class EnergyNumberDescription(NumberEntityDescription):
    """Describes a persistent Passable Smart Energy Engine number setting."""

    section: str
    field: str


NUMBERS: tuple[EnergyNumberDescription, ...] = (
    EnergyNumberDescription(
        key="supply_rate",
        name="Electricity Supply Rate",
        section="tariffs",
        field="supply_rate",
        native_min_value=0.01,
        native_max_value=1.0,
        native_step=0.00001,
        native_unit_of_measurement="USD/kWh",
        mode=NumberMode.BOX,
        icon="mdi:flash-outline",
    ),
    EnergyNumberDescription(
        key="delivery_rate",
        name="Electricity Delivery Rate",
        section="tariffs",
        field="delivery_rate",
        native_min_value=0.01,
        native_max_value=1.0,
        native_step=0.00001,
        native_unit_of_measurement="USD/kWh",
        mode=NumberMode.BOX,
        icon="mdi:transmission-tower",
    ),
    EnergyNumberDescription(
        key="basic_service_rate",
        name="Utility Basic Service Rate",
        section="tariffs",
        field="basic_service_rate",
        native_min_value=0.01,
        native_max_value=1.0,
        native_step=0.00001,
        native_unit_of_measurement="USD/kWh",
        mode=NumberMode.BOX,
        icon="mdi:file-document-outline",
    ),
    EnergyNumberDescription(
        key="meter_read_day",
        name="Billing Cycle Meter Read Day",
        section="billing_cycle",
        field="meter_read_day",
        native_min_value=1,
        native_max_value=28,
        native_step=1,
        mode=NumberMode.BOX,
        icon="mdi:calendar-today",
    ),
    EnergyNumberDescription(
        key="ac_efficiency_override_pct",
        name="Powerwall AC Efficiency Setting",
        section="efficiency",
        field="ac_efficiency_override_pct",
        native_min_value=70.0,
        native_max_value=98.0,
        native_step=0.1,
        native_unit_of_measurement=PERCENTAGE,
        mode=NumberMode.BOX,
        icon="mdi:battery-sync",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Passable Smart Energy Engine number controls."""
    coord: PassableEnergyCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(PassableEnergyNumber(coord, entry, desc) for desc in NUMBERS)


class PassableEnergyNumber(NumberEntity):
    """Persistent .storage-backed number entity."""

    _attr_has_entity_name = True
    entity_description: EnergyNumberDescription

    def __init__(
        self,
        coordinator: PassableEnergyCoordinator,
        entry: ConfigEntry,
        description: EnergyNumberDescription,
    ) -> None:
        self.coordinator = coordinator
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=NAME,
            manufacturer="Passable",
            model="Smart Energy Engine",
        )

    @property
    def native_value(self) -> float | None:
        sec = self.coordinator.storage.data.get(self.entity_description.section, {})
        val = sec.get(self.entity_description.field)
        return float(val) if val is not None else None

    async def async_set_native_value(self, value: float) -> None:
        sec = self.coordinator.storage.data.setdefault(self.entity_description.section, {})
        if self.entity_description.field == "meter_read_day":
            sec[self.entity_description.field] = int(round(value))
        else:
            sec[self.entity_description.field] = round(float(value), 5)
        self.coordinator.storage.mark_dirty()
        await self.coordinator.storage.async_save(force=True)
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()
