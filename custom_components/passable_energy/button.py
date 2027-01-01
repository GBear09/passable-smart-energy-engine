"""Button platform for Passable Smart Energy Engine actions."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, NAME
from .coordinator import PassableEnergyCoordinator

BUTTONS: tuple[ButtonEntityDescription, ...] = (
    ButtonEntityDescription(
        key="refresh_rates",
        name="Refresh Utility Rates",
        icon="mdi:currency-usd",
    ),
    ButtonEntityDescription(
        key="send_advisor_summary",
        name="Send Solar Advisor Summary",
        icon="mdi:message-text-outline",
    ),
    ButtonEntityDescription(
        key="recalculate_plan",
        name="Recalculate Energy Plan",
        icon="mdi:refresh",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Passable Smart Energy Engine buttons."""
    coord: PassableEnergyCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(PassableEnergyButton(coord, entry, desc) for desc in BUTTONS)


class PassableEnergyButton(ButtonEntity):
    """Action button for Passable Smart Energy Engine."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: PassableEnergyCoordinator,
        entry: ConfigEntry,
        description: ButtonEntityDescription,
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

    async def async_press(self) -> None:
        key = self.entity_description.key
        if key == "refresh_rates":
            await self.coordinator.async_refresh_rates()
        elif key == "send_advisor_summary":
            await self.coordinator.async_send_advisor_summary(force=True)
        elif key == "recalculate_plan":
            await self.coordinator.async_request_refresh()
