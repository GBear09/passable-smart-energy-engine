"""Config flow for Passable Smart Energy Engine."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_BATTERY_OPERATION_MODE,
    CONF_BATTERY_POWER_PRIMARY,
    CONF_BATTERY_SOC_PRIMARY,
    CONF_EV_POWER_ENTITY,
    CONF_FORECAST_PROVIDER,
    CONF_GRID_POWER_PRIMARY,
    CONF_GRID_STATUS_ENTITY,
    CONF_HELIOS_REMAINING_ENTITY,
    CONF_HELIOS_TODAY_ENTITY,
    CONF_HELIOS_TOMORROW_ENTITY,
    CONF_HOME_POWER_PRIMARY,
    CONF_OPENEI_API_KEY,
    CONF_PV_POWER_PRIMARY,
    CONF_SOLCAST_REMAINING_ENTITY,
    CONF_SOLCAST_TODAY_ENTITY,
    CONF_SOLCAST_TOMORROW_ENTITY,
    CONF_SUPPLY_MODE,
    CONF_SUPPLY_SOURCE_URL,
    DEFAULT_AMESBURY_SUPPLY_URL,
    DEFAULT_BATTERY_OPERATION_MODE,
    DEFAULT_BATTERY_POWER_PRIMARY,
    DEFAULT_BATTERY_SOC_PRIMARY,
    DEFAULT_EV_POWER_ENTITY,
    DEFAULT_FORECAST_PROVIDER,
    DEFAULT_GRID_POWER_PRIMARY,
    DEFAULT_GRID_STATUS_ENTITY,
    DEFAULT_HELIOS_REMAINING_ENTITY,
    DEFAULT_HELIOS_TODAY_ENTITY,
    DEFAULT_HELIOS_TOMORROW_ENTITY,
    DEFAULT_HOME_POWER_PRIMARY,
    DEFAULT_PV_POWER_PRIMARY,
    DEFAULT_SOLCAST_REMAINING_ENTITY,
    DEFAULT_SOLCAST_TODAY_ENTITY,
    DEFAULT_SOLCAST_TOMORROW_ENTITY,
    DOMAIN,
    NAME,
)


class PassableEnergyConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle initial setup for Passable Smart Energy Engine."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            return self.async_create_entry(title=NAME, data=user_input)

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_PV_POWER_PRIMARY, default=DEFAULT_PV_POWER_PRIMARY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_HOME_POWER_PRIMARY, default=DEFAULT_HOME_POWER_PRIMARY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_GRID_POWER_PRIMARY, default=DEFAULT_GRID_POWER_PRIMARY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_BATTERY_POWER_PRIMARY, default=DEFAULT_BATTERY_POWER_PRIMARY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_BATTERY_SOC_PRIMARY, default=DEFAULT_BATTERY_SOC_PRIMARY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_GRID_STATUS_ENTITY, default=DEFAULT_GRID_STATUS_ENTITY
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=["binary_sensor", "sensor"])
                ),
                vol.Optional(
                    CONF_BATTERY_OPERATION_MODE, default=DEFAULT_BATTERY_OPERATION_MODE
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="select")),
                vol.Optional(
                    CONF_EV_POWER_ENTITY, default=DEFAULT_EV_POWER_ENTITY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_FORECAST_PROVIDER, default=DEFAULT_FORECAST_PROVIDER
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            {"value": "helios", "label": "Helios Forecast (Recommended)"},
                            {"value": "solcast", "label": "Solcast PV Forecast"},
                        ],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(
                    CONF_HELIOS_TODAY_ENTITY, default=DEFAULT_HELIOS_TODAY_ENTITY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_HELIOS_REMAINING_ENTITY, default=DEFAULT_HELIOS_REMAINING_ENTITY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_HELIOS_TOMORROW_ENTITY, default=DEFAULT_HELIOS_TOMORROW_ENTITY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_SOLCAST_TODAY_ENTITY, default=DEFAULT_SOLCAST_TODAY_ENTITY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_SOLCAST_REMAINING_ENTITY, default=DEFAULT_SOLCAST_REMAINING_ENTITY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(
                    CONF_SOLCAST_TOMORROW_ENTITY, default=DEFAULT_SOLCAST_TOMORROW_ENTITY
                ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
                vol.Optional(CONF_OPENEI_API_KEY, default=""): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return PassableEnergyOptionsFlow(config_entry)


class PassableEnergyOptionsFlow(config_entries.OptionsFlow):
    """Manage optional tariff API keys and source URLs."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            coord = self.hass.data.get(DOMAIN, {}).get(self._config_entry.entry_id)
            if coord:
                changed = False
                if CONF_SUPPLY_MODE in user_input:
                    coord.storage.data["settings"]["supply_mode"] = user_input[CONF_SUPPLY_MODE]
                    changed = True
                if CONF_FORECAST_PROVIDER in user_input:
                    coord.storage.data["settings"]["forecast_provider"] = user_input[
                        CONF_FORECAST_PROVIDER
                    ]
                    changed = True
                if changed:
                    coord.storage.mark_dirty()
                    await coord.storage.async_save(force=True)
            return self.async_create_entry(title="", data=user_input)

        opts = {**self._config_entry.data, **self._config_entry.options}
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_FORECAST_PROVIDER,
                    default=opts.get(CONF_FORECAST_PROVIDER, DEFAULT_FORECAST_PROVIDER),
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            {"value": "helios", "label": "Helios Forecast (Recommended)"},
                            {"value": "solcast", "label": "Solcast PV Forecast"},
                        ],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(
                    CONF_SUPPLY_MODE,
                    default=opts.get(CONF_SUPPLY_MODE, "municipal_fixed"),
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            {"value": "municipal_fixed", "label": "Municipal Aggregation (Fixed)"},
                            {"value": "basic_service", "label": "National Grid Basic Service"},
                        ],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(
                    CONF_SUPPLY_SOURCE_URL,
                    default=opts.get(CONF_SUPPLY_SOURCE_URL, DEFAULT_AMESBURY_SUPPLY_URL),
                ): str,
                vol.Optional(
                    CONF_OPENEI_API_KEY,
                    default=opts.get(CONF_OPENEI_API_KEY, ""),
                ): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
