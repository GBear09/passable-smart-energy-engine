"""Switch platform for Passable Smart Energy Engine feature toggles."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, NAME
from .coordinator import PassableEnergyCoordinator


@dataclass(frozen=True, kw_only=True)
class EnergySwitchDescription(SwitchEntityDescription):
    """Describes a persistent Passable Smart Energy Engine switch."""

    setting_key: str


SWITCHES: tuple[EnergySwitchDescription, ...] = (
    EnergySwitchDescription(
        key="auto_optimize_powerwall",
        name="Auto Optimize Powerwall Mode",
        setting_key="auto_optimize_powerwall",
        icon="mdi:auto-fix",
    ),
    EnergySwitchDescription(
        key="pause_powerwall_for_ev",
        name="Pause Powerwall for EV Charging",
        setting_key="pause_powerwall_for_ev",
        icon="mdi:ev-station",
    ),
    EnergySwitchDescription(
        key="calibrate_solcast_forecast",
        name="Calibrate Solcast Forecast",
        setting_key="calibrate_solcast_forecast",
        icon="mdi:tune",
    ),
    EnergySwitchDescription(
        key="daily_advisor_notifications",
        name="Daily Solar Advisor Notifications",
        setting_key="daily_advisor_notifications",
        icon="mdi:bell-outline",
    ),
    EnergySwitchDescription(
        key="auto_start_washer",
        name="Auto-Start Washer on Solar",
        setting_key="auto_start_washer",
        icon="mdi:washing-machine",
    ),
    EnergySwitchDescription(
        key="auto_start_dryer",
        name="Auto-Start Dryer on Solar",
        setting_key="auto_start_dryer",
        icon="mdi:tumble-dryer",
    ),
    EnergySwitchDescription(
        key="auto_update_rates",
        name="Auto-Update Utility Rates",
        setting_key="auto_update_rates",
        icon="mdi:update",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Passable Smart Energy Engine switches."""
    coord: PassableEnergyCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(PassableEnergySwitch(coord, entry, desc) for desc in SWITCHES)


class PassableEnergySwitch(SwitchEntity):
    """Persistent .storage-backed feature switch."""

    _attr_has_entity_name = True
    entity_description: EnergySwitchDescription

    def __init__(
        self,
        coordinator: PassableEnergyCoordinator,
        entry: ConfigEntry,
        description: EnergySwitchDescription,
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
    def is_on(self) -> bool:
        return bool(
            self.coordinator.storage.data.get("settings", {}).get(
                self.entity_description.setting_key, True
            )
        )

    async def async_turn_on(self, **kwargs) -> None:
        self.coordinator.storage.data.setdefault("settings", {})[
            self.entity_description.setting_key
        ] = True
        self.coordinator.storage.mark_dirty()
        await self.coordinator.storage.async_save(force=True)
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs) -> None:
        self.coordinator.storage.data.setdefault("settings", {})[
            self.entity_description.setting_key
        ] = False
        self.coordinator.storage.mark_dirty()
        await self.coordinator.storage.async_save(force=True)
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()
