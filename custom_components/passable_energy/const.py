"""Constants for the Passable Smart Energy Engine integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "passable_energy"
NAME = "Passable Smart Energy Engine"
STORAGE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}.ledger"
FRONTEND_URL_PATH = "/passable_energy_frontend/passable-solar-flow-card.js"

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SWITCH,
    Platform.BUTTON,
]

# Services
SERVICE_REFRESH_RATES = "refresh_rates"
SERVICE_RECALCULATE = "recalculate"
SERVICE_START_APPLIANCE = "start_appliance"
SERVICE_RESET_BILLING_CYCLE = "reset_billing_cycle"

# Config / Options Keys
CONF_PV_POWER_PRIMARY = "pv_power_primary"
CONF_PV_POWER_FALLBACK = "pv_power_fallback"
CONF_PV_NAMEPLATE_ENTITY = "pv_nameplate_entity"
CONF_HOME_POWER_PRIMARY = "home_power_primary"
CONF_HOME_POWER_FALLBACK = "home_power_fallback"
CONF_HOME_ENERGY_DAILY_ENTITY = "home_energy_daily_entity"
CONF_GRID_POWER_PRIMARY = "grid_power_primary"
CONF_GRID_POWER_FALLBACK = "grid_power_fallback"
CONF_GRID_STATUS_ENTITY = "grid_status_entity"
CONF_GRID_IMPORTED_TODAY_ENTITY = "grid_imported_today_entity"
CONF_GRID_EXPORTED_TODAY_ENTITY = "grid_exported_today_entity"
CONF_SOLAR_GENERATED_TODAY_ENTITY = "solar_generated_today_entity"
CONF_BATTERY_POWER_PRIMARY = "battery_power_primary"
CONF_BATTERY_POWER_FALLBACK = "battery_power_fallback"
CONF_BATTERY_SOC_PRIMARY = "battery_soc_primary"
CONF_BATTERY_SOC_FALLBACK = "battery_soc_fallback"
CONF_BATTERY_LIFETIME_CHARGED = "battery_lifetime_charged_entity"
CONF_BATTERY_LIFETIME_DISCHARGED = "battery_lifetime_discharged_entity"
CONF_BATTERY_OPERATION_MODE = "battery_operation_mode_entity"
CONF_BATTERY_GRID_CHARGE_SWITCH = "battery_grid_charge_switch_entity"
CONF_BATTERY_RESERVE_NUMBER = "battery_reserve_number_entity"
CONF_BATTERY_VPP_RESERVE_SENSOR = "battery_vpp_reserve_sensor_entity"
CONF_STORM_WATCH_ENTITY = "storm_watch_active_entity"
CONF_GRID_SERVICES_ACTIVE_ENTITY = "grid_services_active_entity"
CONF_EV_POWER_ENTITY = "ev_power_entity"
CONF_EV_ENERGY_ENTITY = "ev_energy_entity"
CONF_DRYER_ENERGY_ENTITY = "dryer_energy_entity"
CONF_DRYER_POWER_ENTITY = "dryer_power_entity"
CONF_DRYER_ACTIVE_ENTITY = "dryer_active_entity"
CONF_DRYER_STATUS_ENTITY = "dryer_status_entity"
CONF_DRYER_REMOTE_START_ENTITY = "dryer_remote_start_entity"
CONF_DRYER_OPERATION_ENTITY = "dryer_operation_entity"
CONF_WASHER_ENERGY_ENTITY = "washer_energy_entity"
CONF_WASHER_POWER_ENTITY = "washer_power_entity"
CONF_WASHER_ACTIVE_ENTITY = "washer_active_entity"
CONF_WASHER_STATUS_ENTITY = "washer_status_entity"
CONF_WASHER_REMOTE_START_ENTITY = "washer_remote_start_entity"
CONF_WASHER_OPERATION_ENTITY = "washer_operation_entity"
CONF_DISHWASHER_ENERGY_ENTITY = "dishwasher_energy_entity"
CONF_DISHWASHER_POWER_ENTITY = "dishwasher_power_entity"
CONF_DISHWASHER_ACTIVE_ENTITY = "dishwasher_active_entity"
CONF_FORECAST_PROVIDER = "forecast_provider"
FORECAST_PROVIDER_HELIOS = "helios"
FORECAST_PROVIDER_SOLCAST = "solcast"
DEFAULT_FORECAST_PROVIDER = FORECAST_PROVIDER_HELIOS
CONF_HELIOS_TODAY_ENTITY = "helios_today_entity"
CONF_HELIOS_REMAINING_ENTITY = "helios_remaining_entity"
CONF_HELIOS_TOMORROW_ENTITY = "helios_tomorrow_entity"
CONF_HELIOS_POWER_NOW_ENTITY = "helios_power_now_entity"
CONF_HELIOS_PEAK_TIME_ENTITY = "helios_peak_time_entity"
CONF_SOLCAST_TODAY_ENTITY = "solcast_today_entity"
CONF_SOLCAST_REMAINING_ENTITY = "solcast_remaining_entity"
CONF_SOLCAST_TOMORROW_ENTITY = "solcast_tomorrow_entity"
CONF_SOLCAST_POWER_NOW_ENTITY = "solcast_power_now_entity"
CONF_SOLCAST_PEAK_TIME_ENTITY = "solcast_peak_time_entity"
CONF_OPENEI_API_KEY = "openei_api_key"
CONF_NOTIFICATION_SCRIPT = "notification_script"
CONF_NOTIFICATION_TARGET = "notification_target"
CONF_SUPPLY_SOURCE_URL = "supply_source_url"
CONF_SUPPLY_MODE = "supply_mode"

# Verified Live Entity Defaults (SPAN Local-First + Tesla Fleet Secondary)
DEFAULT_PV_POWER_PRIMARY = "sensor.span_panel_pv_power"
DEFAULT_PV_POWER_FALLBACK = "sensor.my_home_solar_power"
DEFAULT_PV_NAMEPLATE_ENTITY = "sensor.span_panel_pv_nameplate_capacity"
DEFAULT_HOME_POWER_PRIMARY = "sensor.span_panel_site_power"
DEFAULT_HOME_POWER_FALLBACK = "sensor.my_home_load_power"
DEFAULT_HOME_ENERGY_DAILY_ENTITY = "sensor.total_home_energy_daily"
DEFAULT_GRID_POWER_PRIMARY = "sensor.span_panel_grid_power"
DEFAULT_GRID_POWER_FALLBACK = "sensor.my_home_grid_power"
DEFAULT_GRID_STATUS_ENTITY = "binary_sensor.power_grid_status"
DEFAULT_GRID_IMPORTED_TODAY_ENTITY = "sensor.my_home_grid_imported"
DEFAULT_GRID_EXPORTED_TODAY_ENTITY = "sensor.my_home_grid_exported"
DEFAULT_SOLAR_GENERATED_TODAY_ENTITY = "sensor.my_home_solar_generated"
DEFAULT_BATTERY_POWER_PRIMARY = "sensor.span_panel_battery_battery_power"
DEFAULT_BATTERY_POWER_FALLBACK = "sensor.my_home_battery_power"
DEFAULT_BATTERY_SOC_PRIMARY = "sensor.span_panel_span_storage_battery_percentage"
DEFAULT_BATTERY_SOC_FALLBACK = "sensor.my_home_percentage_charged"
DEFAULT_BATTERY_LIFETIME_CHARGED = "sensor.powerwall_lifetime_charged"
DEFAULT_BATTERY_LIFETIME_DISCHARGED = "sensor.powerwall_lifetime_discharged"
DEFAULT_BATTERY_OPERATION_MODE = "select.my_home_operation_mode"
DEFAULT_BATTERY_GRID_CHARGE_SWITCH = "switch.my_home_allow_charging_from_grid"
DEFAULT_BATTERY_RESERVE_NUMBER = "number.my_home_backup_reserve"
DEFAULT_BATTERY_VPP_RESERVE_SENSOR = "sensor.my_home_vpp_backup_reserve"
DEFAULT_STORM_WATCH_ENTITY = "binary_sensor.my_home_storm_watch_active"
DEFAULT_GRID_SERVICES_ACTIVE_ENTITY = "binary_sensor.my_home_grid_services_active"

DEFAULT_EV_POWER_ENTITY = "sensor.span_panel_kia_ev9_power"
DEFAULT_EV_ENERGY_ENTITY = "sensor.span_panel_kia_ev9_consumed_energy"

DEFAULT_DRYER_ENERGY_ENTITY = "sensor.span_panel_dryer_consumed_energy"
DEFAULT_DRYER_POWER_ENTITY = "sensor.span_panel_dryer_power"
DEFAULT_DRYER_ACTIVE_ENTITY = "binary_sensor.dryer_active"
DEFAULT_DRYER_STATUS_ENTITY = "sensor.dryer_current_status"
DEFAULT_DRYER_REMOTE_START_ENTITY = "binary_sensor.dryer_remote_start"
DEFAULT_DRYER_OPERATION_ENTITY = "select.dryer_operation"

DEFAULT_WASHER_ENERGY_ENTITY = "sensor.span_panel_lights_outlets_laundry_room_consumed_energy"
DEFAULT_WASHER_POWER_ENTITY = "sensor.span_panel_lights_outlets_laundry_room_power"
DEFAULT_WASHER_ACTIVE_ENTITY = "binary_sensor.washer_active"
DEFAULT_WASHER_STATUS_ENTITY = "sensor.washer_current_status"
DEFAULT_WASHER_REMOTE_START_ENTITY = "binary_sensor.washer_remote_start"
DEFAULT_WASHER_OPERATION_ENTITY = "select.washer_operation"

DEFAULT_DISHWASHER_ENERGY_ENTITY = "sensor.span_panel_dishwasher_consumed_energy"
DEFAULT_DISHWASHER_POWER_ENTITY = "sensor.span_panel_dishwasher_power"
DEFAULT_DISHWASHER_ACTIVE_ENTITY = "binary_sensor.dishwasher_active"

DEFAULT_HELIOS_TODAY_ENTITY = "sensor.helios_forecast_energy_day_1"
DEFAULT_HELIOS_REMAINING_ENTITY = "sensor.helios_forecast_energy_today_remaining"
DEFAULT_HELIOS_TOMORROW_ENTITY = "sensor.helios_forecast_energy_day_2"
DEFAULT_HELIOS_POWER_NOW_ENTITY = "sensor.helios_forecast_power_now"
DEFAULT_HELIOS_PEAK_TIME_ENTITY = "sensor.helios_forecast_peak_time_day_1"
DEFAULT_HELIOS_CALIBRATION_RATIO = 1.0

DEFAULT_SOLCAST_TODAY_ENTITY = "sensor.solcast_pv_forecast_forecast_today"
DEFAULT_SOLCAST_REMAINING_ENTITY = "sensor.solcast_pv_forecast_forecast_remaining_today"
DEFAULT_SOLCAST_TOMORROW_ENTITY = "sensor.solcast_pv_forecast_forecast_tomorrow"
DEFAULT_SOLCAST_POWER_NOW_ENTITY = "sensor.solcast_pv_forecast_power_now"
DEFAULT_SOLCAST_PEAK_TIME_ENTITY = "sensor.solcast_pv_forecast_peak_time_today"

DEFAULT_NOTIFICATION_SCRIPT = "script.intelligent_notification"
DEFAULT_NOTIFICATION_TARGET = "all"
DEFAULT_AMESBURY_SUPPLY_URL = "https://colonialpowergroup.com/amesbury/"
DEFAULT_MASSGOV_BASIC_SERVICE_URL = (
    "https://www.mass.gov/info-details/basic-service-information-and-rates"
)
DEFAULT_OPENEI_API_URL = "https://api.openei.org/utility_rates"

# Verified National Grid MA Rate R-1 Bill Defaults (Nov 24 - Dec 28, 2026)
DEFAULT_DELIVERY_RIDERS: dict[str, float] = {
    "distribution": 0.12500,
    "transition": -0.00029,
    "transmission": 0.05464,
    "energy_efficiency": 0.02713,
    "renewables": 0.00050,
    "net_meter_recovery": 0.02451,
    "distributed_solar": 0.00935,
    "ev_program": 0.00315,
    "electric_sec_modern": 0.00006,
}
DEFAULT_CUSTOMER_CHARGE_USD = 10.00
DEFAULT_DELIVERY_RATE = round(sum(DEFAULT_DELIVERY_RIDERS.values()), 5)  # 0.24405
DEFAULT_SUPPLY_RATE = 0.16761  # Amesbury Community Choice (First Point Power, Oct 2026 - Oct 2028)
DEFAULT_BASIC_SERVICE_RATE = 0.17185  # National Grid MA Fixed Basic Service (Aug 2026 - Jan 2027)
DEFAULT_SUPPLY_TERM = "Oct 2026 - Oct 2028"
DEFAULT_METER_READ_DAY = 28
DEFAULT_NET_IMPORT_BUFFER_KWH = 25.0

# MA EV Off-Peak Charging Program (Charge Smart MA)
DEFAULT_EV_OFFPEAK_SUMMER_RATE = 0.05  # Jun 1 - Sep 30
DEFAULT_EV_OFFPEAK_WINTER_RATE = 0.03  # Oct 1 - May 31
EV_OFFPEAK_START_HOUR = 21
EV_OFFPEAK_END_HOUR = 13

# Powerwall 3 Efficiency & Optimizer Defaults
DEFAULT_BATTERY_CAPACITY_KWH = 13.5
DEFAULT_DC_PACK_EFFICIENCY_PCT = 95.7
DEFAULT_AC_EFFECTIVE_EFFICIENCY_PCT = 89.0
DEFAULT_IDLE_TARE_W = 32.0
DEFAULT_DC_MIN_THROUGHPUT_KWH = 50.0
DEFAULT_DC_SOC_BAND_LOW = 49.0
DEFAULT_DC_SOC_BAND_HIGH = 51.0
DEFAULT_INVERTER_EXPORT_EFF = 0.975
DEFAULT_INVERTER_BASE_LOAD_EFF = 0.928
DEFAULT_MODE_HYSTERESIS_USD = 0.006  # ~1.5% deadband
DEFAULT_MODE_MIN_DWELL_SECONDS = 1800  # 30 minutes
DEFAULT_EV_START_WATTS = 500.0
DEFAULT_EV_STOP_WATTS = 100.0
DEFAULT_EV_STOP_HOLD_SECONDS = 180  # 3 minutes
DEFAULT_VPP_HOLD_SECONDS = 120  # 2 minutes
DEFAULT_VPP_MIN_DISCHARGE_KW = 0.5
DEFAULT_VPP_MIN_EXPORT_KW = 1.0

# Appliance Defaults (Seeded from observed historical EMAs)
DEFAULT_DRYER_CYCLE_KWH = 2.218
DEFAULT_DRYER_CYCLE_MIN = 55.0
DEFAULT_DRYER_MIN_VALID_KWH = 0.10

DEFAULT_WASHER_CYCLE_KWH = 0.195
DEFAULT_WASHER_CYCLE_MIN = 45.0
DEFAULT_WASHER_MIN_VALID_KWH = 0.04

DEFAULT_DISHWASHER_CYCLE_KWH = 0.940
DEFAULT_DISHWASHER_CYCLE_MIN = 135.0
DEFAULT_DISHWASHER_MIN_VALID_KWH = 0.15

# Default 24-hour base home load profile (~15.7 kWh/day, excl. EV9, dryer, washer, dishwasher)
DEFAULT_HOURLY_LOAD_KWH: list[float] = [
    0.38, 0.36, 0.37, 0.36, 0.60, 0.82,  # 00-05 overnight & pre-dawn
    0.96, 0.94, 0.80,                    # 06-08 morning
    0.64, 0.78, 0.78, 0.64, 0.84, 0.76, 0.72,  # 09-15 midday
    0.88, 0.96, 0.55, 0.52, 0.56, 0.58,  # 16-21 dinner & evening
    0.48, 0.40,                          # 22-23 wind-down
]

DEFAULT_TYPICAL_NON_EV_DAILY_KWH = 18.4
DEFAULT_LAUNDRY_DAY_DAILY_KWH = 19.8
DEFAULT_NON_LAUNDRY_DAY_DAILY_KWH = 15.5
LAUNDRY_DAY_MIN_DRYER_KWH = 0.5
LAUNDRY_DAY_MIN_WASHER_KWH = 0.15

DEFAULT_SOLCAST_CALIBRATION_RATIO = 0.85
SOLCAST_CALIBRATION_MIN = 0.55
SOLCAST_CALIBRATION_MAX = 1.25
SOLCAST_MIN_FORECAST_FOR_CAL_KWH = 3.0

OFF_GRID_STATES = frozenset({
    "off",
    "false",
    "0",
    "offline",
    "outage",
    "islanded",
    "off_grid",
    "off-grid",
    "off_grid_unintentional",
    "off_grid_intentional",
    "disconnected",
    "dsm_off_grid",
    "dsm_grid_down",
    "panel_off_grid",
    "panel_backup",
})

ACTIVE_DRYER_STATUSES = frozenset({"running", "cooling", "wrinkle_care"})
ACTIVE_WASHER_STATUSES = frozenset({
    "running",
    "spinning",
    "rinsing",
    "prewash",
    "detecting",
    "drying",
    "refreshing",
    "add_drain",
    "rinse_hold",
})

# Notification tags
TAG_DAILY_ADVISOR = "solar-appliance-daily"
TAG_RATE_UPDATE = "ngrid_rate_update"
TAG_LG_INSTRUCTIONS = "lg-remote-instructions"
TAG_EV_ON_PEAK = "ev9_on_peak_warning"
