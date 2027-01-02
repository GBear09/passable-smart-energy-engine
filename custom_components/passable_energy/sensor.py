"""Sensor platform for Passable Smart Energy Engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME
from .coordinator import PassableEnergyCoordinator


@dataclass(frozen=True, kw_only=True)
class EnergySensorDescription(SensorEntityDescription):
    """Describes a Passable Smart Energy Engine sensor."""

    value_fn: Callable[[dict[str, Any]], Any]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


SENSORS: tuple[EnergySensorDescription, ...] = (
    EnergySensorDescription(
        key="import_rate",
        name="Import Rate",
        native_unit_of_measurement="USD/kWh",
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:transmission-tower-import",
        value_fn=lambda d: d["tariff"]["import_rate"],
        attrs_fn=lambda d: {
            "supply_rate": d["tariff"]["supply_rate"],
            "delivery_rate": d["tariff"]["delivery_rate"],
            "customer_charge_usd": d["tariffs_meta"].get("customer_charge_usd"),
            "delivery_riders": d["tariffs_meta"].get("delivery_riders"),
            "supply_provider": d["tariffs_meta"].get("supply_provider"),
            "supply_term": d["tariffs_meta"].get("supply_term"),
            "last_rate_check": d["tariffs_meta"].get("last_rate_check"),
            "last_rate_source_status": d["tariffs_meta"].get("last_rate_source_status"),
        },
    ),
    EnergySensorDescription(
        key="effective_export_rate",
        name="Effective Export Rate",
        native_unit_of_measurement="USD/kWh",
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:transmission-tower-export",
        value_fn=lambda d: d["tariff"]["effective_export_rate"],
        attrs_fn=lambda d: {
            "billing_regime": d["tariff"]["billing_regime"],
            "is_net_import_billing": d["tariff"]["is_net_import_billing"],
            "schedule_z_rate": d["tariff"]["schedule_z_rate"],
            "cycle_net_kwh": d["tariff"]["cycle_net_kwh"],
            "projected_cycle_net_kwh": d["tariff"]["projected_cycle_net_kwh"],
        },
    ),
    EnergySensorDescription(
        key="schedule_z_export_rate",
        name="Schedule Z Export Rate",
        native_unit_of_measurement="USD/kWh",
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:currency-usd",
        value_fn=lambda d: d["tariff"]["schedule_z_rate"],
        attrs_fn=lambda d: {"basic_service_rate": d["tariff"]["basic_service_rate"]},
    ),
    EnergySensorDescription(
        key="powerwall_ac_efficiency",
        name="Powerwall AC Efficiency",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery-check",
        value_fn=lambda d: d["efficiency"]["ac_effective_efficiency_pct"],
        attrs_fn=lambda d: {
            "dc_pack_efficiency_pct": d["efficiency"]["dc_pack_efficiency_pct"],
            "idle_tare_w": d["efficiency"]["idle_tare_w"],
            "samples": d["efficiency"]["samples"],
            "last_updated": d["efficiency"]["last_updated"],
        },
    ),
    EnergySensorDescription(
        key="powerwall_dc_efficiency",
        name="Powerwall DC Efficiency",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery-heart-variant",
        value_fn=lambda d: d["efficiency"]["dc_pack_efficiency_pct"],
    ),
    EnergySensorDescription(
        key="powerwall_strategy",
        name="Powerwall Strategy",
        icon="mdi:home-battery-outline",
        value_fn=lambda d: d["strategy"]["label"],
        attrs_fn=lambda d: {
            "reason": d["strategy"]["reason"],
            "target_mode": d["strategy"]["target_mode"],
            "storage_value_rate": d["strategy"]["storage_value_rate"],
            "effective_export_rate": d["tariff"]["effective_export_rate"],
            "spread_usd": d["strategy"]["spread_usd"],
            "billing_regime": d["tariff"]["billing_regime"],
            "ev_pause_engaged": d["ev_pause_engaged"],
            "vpp_event_active": d["vpp_event_active"],
            "storm_watch_active": d["storm_watch_active"],
        },
    ),
    EnergySensorDescription(
        key="calibrated_forecast_today",
        name="Calibrated Solar Forecast Today",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        icon="mdi:solar-power",
        value_fn=lambda d: d["forecast"]["calibrated_today_kwh"],
        attrs_fn=lambda d: {
            "forecast_provider": d["forecast"]["provider"],
            "calibration_factor": d["forecast"]["calibration_factor"],
            "peak_kw": d["forecast"]["peak_kw"],
            "calibrated_curve": d["forecast"]["calibrated_curve"],
        },
    ),
    EnergySensorDescription(
        key="calibrated_forecast_remaining",
        name="Calibrated Solar Forecast Remaining",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        icon="mdi:solar-power-variant",
        value_fn=lambda d: d["forecast"]["calibrated_remaining_kwh"],
    ),
    EnergySensorDescription(
        key="calibrated_forecast_tomorrow",
        name="Calibrated Solar Forecast Tomorrow",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        icon="mdi:weather-sunny",
        value_fn=lambda d: d["forecast"]["calibrated_tomorrow_kwh"],
    ),
    EnergySensorDescription(
        key="daytime_solar_surplus",
        name="Daytime Solar Surplus Remaining",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        icon="mdi:solar-panel-large",
        value_fn=lambda d: d["forecast"]["daytime_surplus_remaining_kwh"],
        attrs_fn=lambda d: {
            "possible_laundry_loads": d["forecast"]["possible_laundry_loads"],
            "possible_dryer_loads": d["forecast"]["possible_dryer_loads"],
            "possible_washer_loads": d["forecast"]["possible_washer_loads"],
            "possible_dishwasher_loads": d["forecast"]["possible_dishwasher_loads"],
            "laundry_cycle_cost_usd": d["forecast"]["laundry_cycle_cost_usd"],
            "dishwasher_cycle_cost_usd": d["forecast"]["dishwasher_cycle_cost_usd"],
        },
    ),
    EnergySensorDescription(
        key="optimal_window_start",
        name="Optimal Solar Window Start",
        device_class=SensorDeviceClass.TIMESTAMP,
        icon="mdi:clock-start",
        value_fn=lambda d: d["forecast"]["window_start_dt"],
    ),
    EnergySensorDescription(
        key="optimal_window_end",
        name="Optimal Solar Window End",
        device_class=SensorDeviceClass.TIMESTAMP,
        icon="mdi:clock-end",
        value_fn=lambda d: d["forecast"]["window_end_dt"],
    ),
    EnergySensorDescription(
        key="possible_laundry_loads",
        name="Possible Laundry Loads",
        icon="mdi:washing-machine",
        value_fn=lambda d: d["forecast"]["possible_laundry_loads"],
        attrs_fn=lambda d: {
            "possible_dryer_loads": d["forecast"]["possible_dryer_loads"],
            "possible_washer_loads": d["forecast"]["possible_washer_loads"],
            "possible_dishwasher_loads": d["forecast"]["possible_dishwasher_loads"],
            "laundry_cycle_cost_usd": d["forecast"]["laundry_cycle_cost_usd"],
        },
    ),
    EnergySensorDescription(
        key="avg_dryer_cycle_kwh",
        name="Avg Dryer Cycle Energy",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        icon="mdi:tumble-dryer",
        value_fn=lambda d: d["appliances"]["dryer"]["avg_kwh"],
        attrs_fn=lambda d: d["appliances"]["dryer"],
    ),
    EnergySensorDescription(
        key="avg_washer_cycle_kwh",
        name="Avg Washer Cycle Energy",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        icon="mdi:washing-machine",
        value_fn=lambda d: d["appliances"]["washer"]["avg_kwh"],
        attrs_fn=lambda d: d["appliances"]["washer"],
    ),
    EnergySensorDescription(
        key="avg_dishwasher_cycle_kwh",
        name="Avg Dishwasher Cycle Energy",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        icon="mdi:dishwasher",
        value_fn=lambda d: d["appliances"]["dishwasher"]["avg_kwh"],
        attrs_fn=lambda d: d["appliances"]["dishwasher"],
    ),
    EnergySensorDescription(
        key="daily_non_ev_baseline_kwh",
        name="Daily Non-EV Baseline Energy",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        icon="mdi:home-lightning-bolt-outline",
        value_fn=lambda d: d["forecast"]["daily_non_ev_baseline_kwh"],
        attrs_fn=lambda d: {
            "typical_non_ev_daily_kwh": d["daily_usage"]["typical_non_ev_kwh"],
            "laundry_day_daily_kwh": d["daily_usage"]["laundry_day_kwh"],
            "non_laundry_day_daily_kwh": d["daily_usage"]["non_laundry_day_kwh"],
            "today_non_ev_kwh": d["daily_usage"]["today_non_ev_kwh"],
            "today_base_kwh": d["daily_usage"]["today_base_kwh"],
            "today_discretionary_kwh": d["daily_usage"]["today_discretionary_kwh"],
            "today_ev_kwh": d["daily_usage"]["today_ev_kwh"],
            "is_laundry_day_today": d["daily_usage"]["is_laundry_day_today"],
            "excluded_circuits": d["daily_usage"]["excluded_circuits"],
            "samples_total": d["daily_usage"]["samples_total"],
            "samples_laundry": d["daily_usage"]["samples_laundry"],
            "samples_non_laundry": d["daily_usage"]["samples_non_laundry"],
        },
    ),
    EnergySensorDescription(
        key="typical_daily_home_kwh",
        name="Typical Daily Home Energy",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        icon="mdi:home-analytics",
        value_fn=lambda d: d["daily_usage"]["typical_non_ev_kwh"],
        attrs_fn=lambda d: {
            "base_daily_kwh": d["daily_usage"]["base_daily_kwh"],
            "laundry_day_kwh": d["daily_usage"]["laundry_day_kwh"],
            "non_laundry_day_kwh": d["daily_usage"]["non_laundry_day_kwh"],
            "laundry_day_delta_kwh": d["daily_usage"]["laundry_day_delta_kwh"],
            "today_non_ev_kwh": d["daily_usage"]["today_non_ev_kwh"],
            "today_base_kwh": d["daily_usage"]["today_base_kwh"],
            "today_discretionary_kwh": d["daily_usage"]["today_discretionary_kwh"],
            "is_laundry_day_today": d["daily_usage"]["is_laundry_day_today"],
            "excluded_circuits": d["daily_usage"]["excluded_circuits"],
            "samples_total": d["daily_usage"]["samples_total"],
            "samples_laundry": d["daily_usage"]["samples_laundry"],
            "samples_non_laundry": d["daily_usage"]["samples_non_laundry"],
            "last_completed_day": d["daily_usage"]["last_completed_day"],
            "last_day_type": d["daily_usage"]["last_day_type"],
        },
    ),
    EnergySensorDescription(
        key="billing_cycle_net_kwh",
        name="Billing Cycle Net Energy",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        icon="mdi:meter-electric",
        value_fn=lambda d: d["tariff"]["cycle_net_kwh"],
        attrs_fn=lambda d: {
            "period_start": d["billing_cycle"].get("period_start"),
            "period_end": d["billing_cycle"].get("period_end"),
            "imported_kwh": d["billing_cycle"].get("imported_kwh"),
            "exported_kwh": d["billing_cycle"].get("exported_kwh"),
            "projected_cycle_net_kwh": d["tariff"]["projected_cycle_net_kwh"],
            "billing_regime": d["tariff"]["billing_regime"],
            "cycle_days_elapsed": d["tariff"]["cycle_days_elapsed"],
            "cycle_days_remaining": d["tariff"]["cycle_days_remaining"],
        },
    ),
    EnergySensorDescription(
        key="ev_offpeak_credit_cycle",
        name="EV Off-Peak Credit (Cycle)",
        native_unit_of_measurement="USD",
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:ev-station",
        value_fn=lambda d: d["billing_cycle"].get("ev_offpeak_credit_usd", 0.0),
        attrs_fn=lambda d: {
            "ev_offpeak_kwh": d["billing_cycle"].get("ev_offpeak_kwh", 0.0),
            "ev_onpeak_kwh": d["billing_cycle"].get("ev_onpeak_kwh", 0.0),
            "current_credit_rate": d["tariff"]["ev_offpeak_credit_rate"],
            "offpeak_active": d["tariff"]["ev_offpeak_active"],
        },
    ),
    EnergySensorDescription(
        key="local_battery_soc",
        name="Local Battery SoC",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:battery",
        value_fn=lambda d: d["telemetry"]["battery_soc"],
        attrs_fn=lambda d: {"source": d["telemetry"]["battery_soc_source"]},
    ),
    EnergySensorDescription(
        key="local_solar_power_kw",
        name="Local Solar Power",
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:solar-power",
        value_fn=lambda d: d["telemetry"]["pv_kw"],
        attrs_fn=lambda d: {"source": d["telemetry"]["pv_source"]},
    ),
    EnergySensorDescription(
        key="local_home_load_kw",
        name="Local Home Load Power",
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:home-lightning-bolt",
        value_fn=lambda d: d["telemetry"]["home_kw"],
        attrs_fn=lambda d: {"source": d["telemetry"]["home_source"]},
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Passable Smart Energy Engine sensors."""
    coord: PassableEnergyCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(PassableEnergySensor(coord, entry, desc) for desc in SENSORS)


class PassableEnergySensor(CoordinatorEntity[PassableEnergyCoordinator], SensorEntity):
    """Representation of a Passable Smart Energy Engine sensor."""

    _attr_has_entity_name = True
    entity_description: EnergySensorDescription

    def __init__(
        self,
        coordinator: PassableEnergyCoordinator,
        entry: ConfigEntry,
        description: EnergySensorDescription,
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
    def native_value(self) -> Any:
        if not self.coordinator.data:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.coordinator.data or not self.entity_description.attrs_fn:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)
