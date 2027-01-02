"""Coordinator and Powerwall 3 financial optimizer for Passable Smart Energy Engine."""

from __future__ import annotations

import asyncio
import datetime
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .appliances import (
    format_daily_advisor_payload,
    format_lg_instructions_payload,
    should_auto_start_appliance,
    update_appliance_cycle_ledger,
)
from .const import (
    ACTIVE_DRYER_STATUSES,
    ACTIVE_WASHER_STATUSES,
    CONF_BATTERY_GRID_CHARGE_SWITCH,
    CONF_BATTERY_LIFETIME_CHARGED,
    CONF_BATTERY_LIFETIME_DISCHARGED,
    CONF_BATTERY_OPERATION_MODE,
    CONF_BATTERY_POWER_FALLBACK,
    CONF_BATTERY_POWER_PRIMARY,
    CONF_BATTERY_SOC_FALLBACK,
    CONF_BATTERY_SOC_PRIMARY,
    CONF_DISHWASHER_ACTIVE_ENTITY,
    CONF_DISHWASHER_ENERGY_ENTITY,
    CONF_DISHWASHER_POWER_ENTITY,
    CONF_DRYER_ACTIVE_ENTITY,
    CONF_DRYER_ENERGY_ENTITY,
    CONF_DRYER_OPERATION_ENTITY,
    CONF_DRYER_REMOTE_START_ENTITY,
    CONF_DRYER_STATUS_ENTITY,
    CONF_EV_ENERGY_ENTITY,
    CONF_EV_POWER_ENTITY,
    CONF_FORECAST_PROVIDER,
    CONF_GRID_EXPORTED_TODAY_ENTITY,
    CONF_GRID_IMPORTED_TODAY_ENTITY,
    CONF_GRID_POWER_FALLBACK,
    CONF_GRID_POWER_PRIMARY,
    CONF_GRID_SERVICES_ACTIVE_ENTITY,
    CONF_GRID_STATUS_ENTITY,
    CONF_HELIOS_PEAK_TIME_ENTITY,
    CONF_HELIOS_POWER_NOW_ENTITY,
    CONF_HELIOS_REMAINING_ENTITY,
    CONF_HELIOS_TODAY_ENTITY,
    CONF_HELIOS_TOMORROW_ENTITY,
    CONF_HOME_ENERGY_DAILY_ENTITY,
    CONF_HOME_POWER_FALLBACK,
    CONF_HOME_POWER_PRIMARY,
    CONF_NOTIFICATION_SCRIPT,
    CONF_NOTIFICATION_TARGET,
    CONF_OPENEI_API_KEY,
    CONF_PV_POWER_FALLBACK,
    CONF_PV_POWER_PRIMARY,
    CONF_SOLAR_GENERATED_TODAY_ENTITY,
    CONF_SOLCAST_PEAK_TIME_ENTITY,
    CONF_SOLCAST_REMAINING_ENTITY,
    CONF_SOLCAST_TODAY_ENTITY,
    CONF_SOLCAST_TOMORROW_ENTITY,
    CONF_STORM_WATCH_ENTITY,
    CONF_SUPPLY_MODE,
    CONF_SUPPLY_SOURCE_URL,
    CONF_WASHER_ACTIVE_ENTITY,
    CONF_WASHER_ENERGY_ENTITY,
    CONF_WASHER_OPERATION_ENTITY,
    CONF_WASHER_REMOTE_START_ENTITY,
    CONF_WASHER_STATUS_ENTITY,
    DEFAULT_AMESBURY_SUPPLY_URL,
    DEFAULT_BATTERY_GRID_CHARGE_SWITCH,
    DEFAULT_BATTERY_LIFETIME_CHARGED,
    DEFAULT_BATTERY_LIFETIME_DISCHARGED,
    DEFAULT_BATTERY_OPERATION_MODE,
    DEFAULT_BATTERY_POWER_FALLBACK,
    DEFAULT_BATTERY_POWER_PRIMARY,
    DEFAULT_BATTERY_SOC_FALLBACK,
    DEFAULT_BATTERY_SOC_PRIMARY,
    DEFAULT_DISHWASHER_ACTIVE_ENTITY,
    DEFAULT_DISHWASHER_ENERGY_ENTITY,
    DEFAULT_DISHWASHER_POWER_ENTITY,
    DEFAULT_DRYER_ACTIVE_ENTITY,
    DEFAULT_DRYER_ENERGY_ENTITY,
    DEFAULT_DRYER_OPERATION_ENTITY,
    DEFAULT_DRYER_REMOTE_START_ENTITY,
    DEFAULT_DRYER_STATUS_ENTITY,
    DEFAULT_EV_ENERGY_ENTITY,
    DEFAULT_EV_POWER_ENTITY,
    DEFAULT_EV_START_WATTS,
    DEFAULT_EV_STOP_HOLD_SECONDS,
    DEFAULT_EV_STOP_WATTS,
    DEFAULT_FORECAST_PROVIDER,
    DEFAULT_GRID_EXPORTED_TODAY_ENTITY,
    DEFAULT_GRID_IMPORTED_TODAY_ENTITY,
    DEFAULT_GRID_POWER_FALLBACK,
    DEFAULT_GRID_POWER_PRIMARY,
    DEFAULT_GRID_SERVICES_ACTIVE_ENTITY,
    DEFAULT_GRID_STATUS_ENTITY,
    DEFAULT_HELIOS_CALIBRATION_RATIO,
    DEFAULT_HELIOS_PEAK_TIME_ENTITY,
    DEFAULT_HELIOS_POWER_NOW_ENTITY,
    DEFAULT_HELIOS_REMAINING_ENTITY,
    DEFAULT_HELIOS_TODAY_ENTITY,
    DEFAULT_HELIOS_TOMORROW_ENTITY,
    DEFAULT_HOME_ENERGY_DAILY_ENTITY,
    DEFAULT_HOME_POWER_FALLBACK,
    DEFAULT_HOME_POWER_PRIMARY,
    DEFAULT_MODE_HYSTERESIS_USD,
    DEFAULT_MODE_MIN_DWELL_SECONDS,
    DEFAULT_LAUNDRY_DAY_DAILY_KWH,
    DEFAULT_NON_LAUNDRY_DAY_DAILY_KWH,
    DEFAULT_NOTIFICATION_SCRIPT,
    DEFAULT_NOTIFICATION_TARGET,
    DEFAULT_PV_POWER_FALLBACK,
    DEFAULT_PV_POWER_PRIMARY,
    DEFAULT_SOLAR_GENERATED_TODAY_ENTITY,
    DEFAULT_SOLCAST_PEAK_TIME_ENTITY,
    DEFAULT_SOLCAST_REMAINING_ENTITY,
    DEFAULT_SOLCAST_TODAY_ENTITY,
    DEFAULT_SOLCAST_TOMORROW_ENTITY,
    DEFAULT_STORM_WATCH_ENTITY,
    DEFAULT_TYPICAL_NON_EV_DAILY_KWH,
    DEFAULT_VPP_HOLD_SECONDS,
    DEFAULT_VPP_MIN_DISCHARGE_KW,
    DEFAULT_VPP_MIN_EXPORT_KW,
    DEFAULT_WASHER_ACTIVE_ENTITY,
    DEFAULT_WASHER_ENERGY_ENTITY,
    DEFAULT_WASHER_OPERATION_ENTITY,
    DEFAULT_WASHER_REMOTE_START_ENTITY,
    DEFAULT_WASHER_STATUS_ENTITY,
    DOMAIN,
    LAUNDRY_DAY_MIN_DRYER_KWH,
    LAUNDRY_DAY_MIN_WASHER_KWH,
    OFF_GRID_STATES,
    TAG_DAILY_ADVISOR,
    TAG_EV_ON_PEAK,
    TAG_LG_INSTRUCTIONS,
    TAG_RATE_UPDATE,
)
from .efficiency import update_powerwall_efficiency_ledger
from .forecast import analyze_forecast_curve, update_forecast_calibration
from .storage import EnergyStorage, compute_billing_period_bounds
from .tariff import async_check_rate_updates, compute_tariff_metrics

_LOGGER = logging.getLogger(__name__)

_EXCLUDED_BASE_CIRCUITS: tuple[str, ...] = ("ev9", "dryer", "washer", "dishwasher")


def _wh_delta_kwh(current_wh: float | None, start_wh: float | None) -> float:
    """Return non-negative kWh delta between two cumulative Wh readings."""
    if current_wh is None or start_wh is None or current_wh < float(start_wh):
        return 0.0
    return (current_wh - float(start_wh)) / 1000.0


def update_daily_usage_and_hourly_base(
    storage_data: dict[str, Any],
    now_local: datetime.datetime,
    *,
    home_today: float | None,
    ev_wh: float | None,
    dryer_wh: float | None,
    washer_wh: float | None,
    dishwasher_wh: float | None,
) -> tuple[dict[str, Any], bool]:
    """Update 24-hour base load EMA (excl. EV9/laundry/DW) and daily laundry vs non-laundry EMAs."""
    dirty = False

    # 1. Hourly base load EMA profile
    ht = storage_data["hourly_tracker"]
    hour_key = now_local.strftime("%Y-%m-%dT%H")
    if home_today is not None:
        if ht.get("hour_key") is None:
            ht["hour_key"] = hour_key
            ht["start_home_kwh"] = round(home_today, 3)
            ht["start_ev_wh"] = round(ev_wh, 1) if ev_wh is not None else None
            ht["start_dryer_wh"] = round(dryer_wh, 1) if dryer_wh is not None else None
            ht["start_washer_wh"] = round(washer_wh, 1) if washer_wh is not None else None
            ht["start_dishwasher_wh"] = round(dishwasher_wh, 1) if dishwasher_wh is not None else None
            dirty = True
        elif ht.get("hour_key") != hour_key:
            prev_home = ht.get("start_home_kwh")
            try:
                prev_hour = int(str(ht["hour_key"]).split("T")[1])
            except (IndexError, ValueError):
                prev_hour = now_local.hour
            if prev_home is not None and home_today >= float(prev_home):
                dh = home_today - float(prev_home)
                excluded_kwh = (
                    _wh_delta_kwh(ev_wh, ht.get("start_ev_wh"))
                    + _wh_delta_kwh(dryer_wh, ht.get("start_dryer_wh"))
                    + _wh_delta_kwh(washer_wh, ht.get("start_washer_wh"))
                    + _wh_delta_kwh(dishwasher_wh, ht.get("start_dishwasher_wh"))
                )
                base_kwh = max(0.1, min(6.0, dh - excluded_kwh))
                if 0.0 < dh < 25.0:
                    bins = storage_data["hourly_load_kwh"]
                    alpha = 0.08
                    bins[prev_hour] = round(
                        alpha * base_kwh + (1.0 - alpha) * float(bins[prev_hour]), 3
                    )
                    dirty = True
            ht["hour_key"] = hour_key
            ht["start_home_kwh"] = round(home_today, 3)
            ht["start_ev_wh"] = round(ev_wh, 1) if ev_wh is not None else None
            ht["start_dryer_wh"] = round(dryer_wh, 1) if dryer_wh is not None else None
            ht["start_washer_wh"] = round(washer_wh, 1) if washer_wh is not None else None
            ht["start_dishwasher_wh"] = round(dishwasher_wh, 1) if dishwasher_wh is not None else None
            dirty = True

    # 2. Daily usage classification & rolling EMAs
    du = storage_data.setdefault("daily_usage", {})
    du.setdefault("typical_non_ev_kwh", DEFAULT_TYPICAL_NON_EV_DAILY_KWH)
    du.setdefault("laundry_day_kwh", DEFAULT_LAUNDRY_DAY_DAILY_KWH)
    du.setdefault("non_laundry_day_kwh", DEFAULT_NON_LAUNDRY_DAY_DAILY_KWH)

    day_key = now_local.date().isoformat()
    if du.get("day_key") is None:
        du["day_key"] = day_key
        du["day_start_ev_wh"] = round(ev_wh, 1) if ev_wh is not None else None
        du["day_start_dryer_wh"] = round(dryer_wh, 1) if dryer_wh is not None else None
        du["day_start_washer_wh"] = round(washer_wh, 1) if washer_wh is not None else None
        du["day_start_dishwasher_wh"] = round(dishwasher_wh, 1) if dishwasher_wh is not None else None
        du["day_last_home_kwh"] = round(home_today, 3) if home_today is not None else None
        du["day_last_ev_kwh"] = 0.0
        du["day_last_dryer_kwh"] = 0.0
        du["day_last_washer_kwh"] = 0.0
        du["day_last_dishwasher_kwh"] = 0.0
        dirty = True
    elif du.get("day_key") != day_key:
        prev_home = du.get("day_last_home_kwh")
        prev_ev = float(du.get("day_last_ev_kwh", 0.0))
        prev_dryer = float(du.get("day_last_dryer_kwh", 0.0))
        prev_washer = float(du.get("day_last_washer_kwh", 0.0))
        if prev_home is not None and 3.0 <= float(prev_home) <= 150.0:
            prev_non_ev = max(0.0, float(prev_home) - prev_ev)
            if 3.0 <= prev_non_ev <= 80.0:
                du["typical_non_ev_kwh"] = round(
                    0.12 * prev_non_ev + 0.88 * float(du["typical_non_ev_kwh"]), 2
                )
                du["samples_total"] = int(du.get("samples_total", 0)) + 1
                was_laundry = (
                    prev_dryer >= LAUNDRY_DAY_MIN_DRYER_KWH
                    or prev_washer >= LAUNDRY_DAY_MIN_WASHER_KWH
                )
                if was_laundry:
                    du["laundry_day_kwh"] = round(
                        0.15 * prev_non_ev + 0.85 * float(du["laundry_day_kwh"]), 2
                    )
                    du["samples_laundry"] = int(du.get("samples_laundry", 0)) + 1
                    du["last_day_type"] = "laundry"
                else:
                    du["non_laundry_day_kwh"] = round(
                        0.15 * prev_non_ev + 0.85 * float(du["non_laundry_day_kwh"]), 2
                    )
                    du["samples_non_laundry"] = int(du.get("samples_non_laundry", 0)) + 1
                    du["last_day_type"] = "non_laundry"
                du["last_completed_day"] = du["day_key"]

        du["day_key"] = day_key
        du["day_start_ev_wh"] = round(ev_wh, 1) if ev_wh is not None else None
        du["day_start_dryer_wh"] = round(dryer_wh, 1) if dryer_wh is not None else None
        du["day_start_washer_wh"] = round(washer_wh, 1) if washer_wh is not None else None
        du["day_start_dishwasher_wh"] = round(dishwasher_wh, 1) if dishwasher_wh is not None else None
        du["day_last_home_kwh"] = round(home_today, 3) if home_today is not None else None
        du["day_last_ev_kwh"] = 0.0
        du["day_last_dryer_kwh"] = 0.0
        du["day_last_washer_kwh"] = 0.0
        du["day_last_dishwasher_kwh"] = 0.0
        dirty = True

    # Late-boot initialization for any Wh baseline that was unavailable at midnight/boot
    for key, val in (
        ("day_start_ev_wh", ev_wh),
        ("day_start_dryer_wh", dryer_wh),
        ("day_start_washer_wh", washer_wh),
        ("day_start_dishwasher_wh", dishwasher_wh),
    ):
        if du.get(key) is None and val is not None:
            du[key] = round(val, 1)
            dirty = True

    today_ev_kwh = _wh_delta_kwh(ev_wh, du.get("day_start_ev_wh"))
    today_dryer_kwh = _wh_delta_kwh(dryer_wh, du.get("day_start_dryer_wh"))
    today_washer_kwh = _wh_delta_kwh(washer_wh, du.get("day_start_washer_wh"))
    today_dishwasher_kwh = _wh_delta_kwh(dishwasher_wh, du.get("day_start_dishwasher_wh"))

    if home_today is not None:
        du["day_last_home_kwh"] = round(home_today, 3)
    du["day_last_ev_kwh"] = round(today_ev_kwh, 3)
    du["day_last_dryer_kwh"] = round(today_dryer_kwh, 3)
    du["day_last_washer_kwh"] = round(today_washer_kwh, 3)
    du["day_last_dishwasher_kwh"] = round(today_dishwasher_kwh, 3)

    base_daily_kwh = round(sum(float(x) for x in storage_data["hourly_load_kwh"]), 2)
    typical_non_ev_kwh = round(float(du["typical_non_ev_kwh"]), 2)
    laundry_day_kwh = round(float(du["laundry_day_kwh"]), 2)
    non_laundry_day_kwh = round(float(du["non_laundry_day_kwh"]), 2)
    today_discretionary_kwh = round(today_dryer_kwh + today_washer_kwh + today_dishwasher_kwh, 2)
    today_non_ev_kwh = (
        round(max(0.0, home_today - today_ev_kwh), 2) if home_today is not None else None
    )
    today_base_kwh = (
        round(max(0.0, today_non_ev_kwh - today_discretionary_kwh), 2)
        if today_non_ev_kwh is not None
        else None
    )
    is_laundry_day_today = (
        today_dryer_kwh >= LAUNDRY_DAY_MIN_DRYER_KWH
        or today_washer_kwh >= LAUNDRY_DAY_MIN_WASHER_KWH
    )

    summary = {
        "base_daily_kwh": base_daily_kwh,
        "typical_non_ev_kwh": typical_non_ev_kwh,
        "laundry_day_kwh": laundry_day_kwh,
        "non_laundry_day_kwh": non_laundry_day_kwh,
        "laundry_day_delta_kwh": round(laundry_day_kwh - non_laundry_day_kwh, 2),
        "today_non_ev_kwh": today_non_ev_kwh,
        "today_base_kwh": today_base_kwh,
        "today_discretionary_kwh": today_discretionary_kwh,
        "today_ev_kwh": round(today_ev_kwh, 2),
        "is_laundry_day_today": is_laundry_day_today,
        "excluded_circuits": list(_EXCLUDED_BASE_CIRCUITS),
        "samples_total": int(du.get("samples_total", 0)),
        "samples_laundry": int(du.get("samples_laundry", 0)),
        "samples_non_laundry": int(du.get("samples_non_laundry", 0)),
        "last_completed_day": du.get("last_completed_day"),
        "last_day_type": du.get("last_day_type"),
    }
    return summary, dirty


def evaluate_powerwall_strategy(
    *,
    grid_online: bool,
    storm_watch_active: bool,
    vpp_active: bool,
    ev_pause_active: bool,
    auto_optimize_enabled: bool,
    current_mode: str | None,
    import_rate: float,
    effective_export_rate: float,
    ac_efficiency_pct: float,
    billing_regime: str,
    last_mode_change_ts: float,
    now_ts: float,
    hysteresis_usd: float = DEFAULT_MODE_HYSTERESIS_USD,
    min_dwell_seconds: float = DEFAULT_MODE_MIN_DWELL_SECONDS,
) -> dict[str, Any]:
    """Pure decision engine for Powerwall 3 operation mode & status label."""
    storage_value_rate = round(import_rate * (ac_efficiency_pct / 100.0), 5)
    spread_usd = round(effective_export_rate - storage_value_rate, 5)
    dwell_ok = (now_ts - float(last_mode_change_ts or 0.0)) >= min_dwell_seconds

    base = {
        "storage_value_rate": storage_value_rate,
        "spread_usd": spread_usd,
        "target_mode": None,
        "should_switch": False,
        "disable_grid_charge": False,
    }

    if not grid_online:
        return {**base, "label": "Off-Grid Backup", "reason": "Grid outage active; non-interference lock"}
    if storm_watch_active:
        return {**base, "label": "Storm Watch Active", "reason": "Tesla Storm Watch active; non-interference lock"}
    if vpp_active:
        return {**base, "label": "VPP Event Active", "reason": "ConnectedSolutions/VPP export active; non-interference lock"}
    if ev_pause_active:
        should_switch = auto_optimize_enabled and current_mode != "backup"
        return {
            **base,
            "label": "Paused (EV9 Charging)",
            "reason": "Local EV9 draw detected; holding Backup so EV does not drain Powerwall",
            "target_mode": "backup",
            "should_switch": should_switch,
            "disable_grid_charge": True,
        }

    if not auto_optimize_enabled:
        return {
            **base,
            "label": f"Manual ({current_mode or 'unknown'})",
            "reason": "Automatic Powerwall mode optimization is disabled",
        }

    # Hysteresis: prefer backup if export >= storage_value + hyst; self_consumption if export <= storage_value - hyst
    if effective_export_rate > (storage_value_rate + hysteresis_usd):
        desired = "backup"
        if billing_regime == "1:1 Net Import":
            label = "Backup (1:1 Net Import)"
            reason = (
                f"1:1 netting credits export at ${effective_export_rate:.3f}/kWh vs. "
                f"${storage_value_rate:.3f}/kWh stored ({ac_efficiency_pct:.1f}% AC eff)"
            )
        else:
            label = "Backup (Export Favored)"
            reason = (
                f"Export credit ${effective_export_rate:.3f}/kWh > "
                f"stored value ${storage_value_rate:.3f}/kWh ({ac_efficiency_pct:.1f}% AC eff)"
            )
    elif effective_export_rate < (storage_value_rate - hysteresis_usd):
        desired = "self_consumption"
        label = "Self-Consumption (Store Solar)"
        reason = (
            f"Stored value ${storage_value_rate:.3f}/kWh ({ac_efficiency_pct:.1f}% AC eff) > "
            f"export credit ${effective_export_rate:.3f}/kWh ({billing_regime})"
        )
    else:
        desired = current_mode if current_mode in ("backup", "self_consumption") else "backup"
        label = f"Hold {desired.replace('_', ' ').title()} (Deadband)"
        reason = (
            f"Export ${effective_export_rate:.3f} within ±${hysteresis_usd:.3f} of "
            f"stored value ${storage_value_rate:.3f}"
        )

    should_switch = current_mode in ("backup", "self_consumption") and current_mode != desired and dwell_ok
    return {
        **base,
        "label": label,
        "reason": reason,
        "target_mode": desired,
        "should_switch": should_switch,
    }


class PassableEnergyCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Unified coordinator for solar forecasting, tariffs, efficiency, EV/VPP, and appliances."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=datetime.timedelta(seconds=60),
        )
        self.entry = entry
        self.storage = EnergyStorage(hass)
        self.actuation_enabled = False
        self._unsubs: list[Any] = []
        self._last_ev_above_ts: float = 0.0
        self._ev_pause_engaged: bool = False
        self._vpp_candidate_since: float | None = None
        self._ev_onpeak_notified_date: str | None = None
        self._appliance_lock = asyncio.Lock()
        self._last_save_ts: float = 0.0

    def _cfg(self, key: str, default: str) -> str:
        val = self.entry.options.get(key, self.entry.data.get(key, default))
        return str(val).strip() if val else default

    def _read_float(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        st = self.hass.states.get(entity_id)
        if not st or st.state in ("unknown", "unavailable", "none", ""):
            return None
        try:
            return float(st.state)
        except (TypeError, ValueError):
            return None

    def _read_power_kw(self, primary_id: str, fallback_id: str | None = None) -> tuple[float, str]:
        """Read power as kW, preferring local primary sensor and converting W->kW automatically."""
        for eid, src in ((primary_id, "local"), (fallback_id, "fallback")):
            if not eid:
                continue
            st = self.hass.states.get(eid)
            if not st or st.state in ("unknown", "unavailable", "none", ""):
                continue
            try:
                val = float(st.state)
            except (TypeError, ValueError):
                continue
            unit = str(st.attributes.get("unit_of_measurement", "")).strip().lower()
            if unit in ("w", "watt", "watts"):
                val /= 1000.0
            elif unit == "mw":
                val *= 1000.0
            return val, src
        return 0.0, "unavailable"

    def _read_energy_wh(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        st = self.hass.states.get(entity_id)
        if not st or st.state in ("unknown", "unavailable", "none", ""):
            return None
        try:
            val = float(st.state)
        except (TypeError, ValueError):
            return None
        unit = str(st.attributes.get("unit_of_measurement", "")).strip().lower()
        if unit == "kwh":
            return val * 1000.0
        return val

    def _is_grid_online(self) -> bool:
        st = self.hass.states.get(self._cfg(CONF_GRID_STATUS_ENTITY, DEFAULT_GRID_STATUS_ENTITY))
        if not st or st.state in ("unknown", "unavailable", "none"):
            return True
        return str(st.state).strip().lower() not in OFF_GRID_STATES

    def _is_appliance_active(self, name: str) -> bool:
        if name == "dryer":
            bs = self.hass.states.get(self._cfg(CONF_DRYER_ACTIVE_ENTITY, DEFAULT_DRYER_ACTIVE_ENTITY))
            if bs and bs.state in ("on", "off"):
                return bs.state == "on"
            st = self.hass.states.get(self._cfg(CONF_DRYER_STATUS_ENTITY, DEFAULT_DRYER_STATUS_ENTITY))
            return bool(st and st.state in ACTIVE_DRYER_STATUSES)
        if name == "washer":
            bs = self.hass.states.get(self._cfg(CONF_WASHER_ACTIVE_ENTITY, DEFAULT_WASHER_ACTIVE_ENTITY))
            if bs and bs.state in ("on", "off"):
                return bs.state == "on"
            st = self.hass.states.get(self._cfg(CONF_WASHER_STATUS_ENTITY, DEFAULT_WASHER_STATUS_ENTITY))
            return bool(st and st.state in ACTIVE_WASHER_STATUSES)
        # Dishwasher
        bs = self.hass.states.get(self._cfg(CONF_DISHWASHER_ACTIVE_ENTITY, DEFAULT_DISHWASHER_ACTIVE_ENTITY))
        if bs and bs.state in ("on", "off"):
            return bs.state == "on"
        pwr = self._read_float(self._cfg(CONF_DISHWASHER_POWER_ENTITY, DEFAULT_DISHWASHER_POWER_ENTITY))
        return bool(pwr is not None and pwr >= 25.0)

    def _is_remote_start_on(self, name: str) -> bool:
        eid = (
            self._cfg(CONF_DRYER_REMOTE_START_ENTITY, DEFAULT_DRYER_REMOTE_START_ENTITY)
            if name == "dryer"
            else self._cfg(CONF_WASHER_REMOTE_START_ENTITY, DEFAULT_WASHER_REMOTE_START_ENTITY)
        )
        st = self.hass.states.get(eid)
        return bool(st and st.state == "on")

    async def async_initialize(self) -> None:
        """Load persistent .storage ledger and seed from existing HA helpers on first boot."""
        now_local = dt_util.now()
        await self.storage.async_load(now_local)
        self._ev_pause_engaged = bool(self.storage.data["advisor"].get("ev_pause_active", False))
        self.storage.seed_from_existing_ha_states(self.hass)
        await self.storage.async_save(force=False)

    def async_setup_listeners(self) -> None:
        """Subscribe to real-time EV, appliance, and notification action events."""
        watch_entities = [
            self._cfg(CONF_EV_POWER_ENTITY, DEFAULT_EV_POWER_ENTITY),
            self._cfg(CONF_GRID_STATUS_ENTITY, DEFAULT_GRID_STATUS_ENTITY),
            self._cfg(CONF_DRYER_REMOTE_START_ENTITY, DEFAULT_DRYER_REMOTE_START_ENTITY),
            self._cfg(CONF_WASHER_REMOTE_START_ENTITY, DEFAULT_WASHER_REMOTE_START_ENTITY),
            self._cfg(CONF_DRYER_ACTIVE_ENTITY, DEFAULT_DRYER_ACTIVE_ENTITY),
            self._cfg(CONF_WASHER_ACTIVE_ENTITY, DEFAULT_WASHER_ACTIVE_ENTITY),
            self._cfg(CONF_DISHWASHER_ACTIVE_ENTITY, DEFAULT_DISHWASHER_ACTIVE_ENTITY),
        ]

        @callback
        def _on_state_change(_event: Event) -> None:
            self.hass.async_create_task(self.async_request_refresh())

        self._unsubs.append(
            async_track_state_change_event(self.hass, watch_entities, _on_state_change)
        )

        async def _on_notification_action(event: Event) -> None:
            act = str((event.data or {}).get("action", "")).strip()
            if act == "SHOW_LG_REMOTE_INSTRUCTIONS":
                await self._async_send_notification(
                    format_lg_instructions_payload(
                        self._cfg(CONF_NOTIFICATION_TARGET, DEFAULT_NOTIFICATION_TARGET)
                    )
                )
            elif act == "DISMISS_LG_INSTRUCTIONS":
                await self._async_send_notification(
                    {"clear_notification": True, "tag": TAG_LG_INSTRUCTIONS}
                )
            elif act == "SOLAR_REMINDER_DISMISS":
                await self._async_send_notification(
                    {"clear_notification": True, "tag": TAG_DAILY_ADVISOR}
                )
            elif act == "START_WASHER_SOLAR":
                await self.async_verified_start_appliance("washer")
                await self._async_send_notification(
                    {"clear_notification": True, "tag": TAG_DAILY_ADVISOR}
                )
            elif act == "START_DRYER_SOLAR":
                await self.async_verified_start_appliance("dryer")
                await self._async_send_notification(
                    {"clear_notification": True, "tag": TAG_DAILY_ADVISOR}
                )

        self._unsubs.append(
            self.hass.bus.async_listen("mobile_app_notification_action", _on_notification_action)
        )
        self._unsubs.append(
            self.hass.bus.async_listen("passable_notification_action", _on_notification_action)
        )

    def async_unload(self) -> None:
        """Unsubscribe all listeners."""
        for unsub in self._unsubs:
            try:
                unsub()
            except Exception:
                pass
        self._unsubs.clear()

    async def _async_send_notification(self, payload: dict[str, Any]) -> None:
        """Send notification via configured notification script (default script.intelligent_notification)."""
        script_eid = self._cfg(CONF_NOTIFICATION_SCRIPT, DEFAULT_NOTIFICATION_SCRIPT)
        if not script_eid or "." not in script_eid:
            return
        domain, service = script_eid.split(".", 1)
        if not self.hass.services.has_service(domain, service):
            _LOGGER.debug("Notification service %s not available.", script_eid)
            return
        try:
            await self.hass.services.async_call(domain, service, payload, blocking=False)
        except Exception as err:
            _LOGGER.warning("Failed sending notification via %s: %s", script_eid, err)

    async def async_refresh_rates(self) -> dict[str, Any]:
        """Run automated tariff updater against non-WAF official sources."""
        tariffs = self.storage.data["tariffs"]
        settings = self.storage.data["settings"]
        session = async_get_clientsession(self.hass)
        result = await async_check_rate_updates(
            session,
            tariffs,
            supply_mode=str(settings.get("supply_mode", "municipal_fixed")),
            supply_source_url=self._cfg(CONF_SUPPLY_SOURCE_URL, DEFAULT_AMESBURY_SUPPLY_URL),
            openei_api_key=self.entry.options.get(
                CONF_OPENEI_API_KEY, self.entry.data.get(CONF_OPENEI_API_KEY, "")
            ),
        )
        self.storage.mark_dirty()
        await self.storage.async_save(force=True)

        changes = result.get("changes") or {}
        if changes:
            lines = [
                f"{k.replace('_', ' ').title()}: ${old:.5f} -> ${new:.5f}/kWh"
                for k, (old, new) in changes.items()
            ]
            await self._async_send_notification({
                "target_person": "myles",
                "title": "Electric Rate Updated",
                "message": "\n".join(lines),
                "tag": TAG_RATE_UPDATE,
                "click_url": "/dashboard-home/solar-stats",
                "notification_icon": "mdi:currency-usd",
            })

        await self.async_request_refresh()
        return result

    async def async_reset_billing_cycle(self) -> None:
        """Reset billing cycle counters anchored to current meter read day."""
        now_local = dt_util.now()
        bc = self.storage.data["billing_cycle"]
        read_day = int(bc.get("meter_read_day", 28))
        start, end = compute_billing_period_bounds(now_local, read_day)
        bc["period_start"] = start.isoformat()
        bc["period_end"] = end.isoformat()
        bc["imported_kwh"] = 0.0
        bc["exported_kwh"] = 0.0
        bc["solar_kwh"] = 0.0
        bc["home_kwh"] = 0.0
        bc["ev_offpeak_kwh"] = 0.0
        bc["ev_onpeak_kwh"] = 0.0
        bc["ev_offpeak_credit_usd"] = 0.0
        self.storage.mark_dirty()
        await self.storage.async_save(force=True)
        await self.async_request_refresh()

    async def async_send_advisor_summary(self, force: bool = True) -> None:
        """Send the daily solar advisor summary notification."""
        if not self.data:
            return
        if not force and not self.storage.data["settings"].get("daily_advisor_notifications", True):
            return
        payload = format_daily_advisor_payload(
            forecast_data=self.data["forecast"],
            ev_charging=bool(self.data["ev_charging_active"]),
            washer_remote_ready=self._is_remote_start_on("washer"),
            washer_active=self._is_appliance_active("washer"),
            dryer_remote_ready=self._is_remote_start_on("dryer"),
            dryer_active=self._is_appliance_active("dryer"),
            powerwall_strategy=str(self.data["strategy"]["label"]),
            target_person=self._cfg(CONF_NOTIFICATION_TARGET, DEFAULT_NOTIFICATION_TARGET),
        )
        await self._async_send_notification(payload)
        self.storage.data["advisor"]["last_notification_date"] = dt_util.now().date().isoformat()
        self.storage.mark_dirty()
        await self.storage.async_save(force=True)

    async def async_verified_start_appliance(self, appliance: str) -> bool:
        """Start LG Washer or Dryer with 2-attempt verification and notification feedback."""
        if appliance not in ("washer", "dryer"):
            return False
        op_entity = (
            self._cfg(CONF_DRYER_OPERATION_ENTITY, DEFAULT_DRYER_OPERATION_ENTITY)
            if appliance == "dryer"
            else self._cfg(CONF_WASHER_OPERATION_ENTITY, DEFAULT_WASHER_OPERATION_ENTITY)
        )
        label = appliance.title()
        async with self._appliance_lock:
            for attempt in (1, 2):
                try:
                    await self.hass.services.async_call(
                        "select",
                        "select_option",
                        {"entity_id": op_entity, "option": "start"},
                        blocking=True,
                    )
                except Exception as err:
                    _LOGGER.warning("Failed calling start on %s (attempt %s): %s", op_entity, attempt, err)

                # Poll up to 15s for active state confirmation
                for _ in range(15):
                    await asyncio.sleep(1)
                    if self._is_appliance_active(appliance):
                        suffix = " (on the second attempt)." if attempt == 2 else "!"
                        await self._async_send_notification({
                            "target_person": self._cfg(CONF_NOTIFICATION_TARGET, DEFAULT_NOTIFICATION_TARGET),
                            "title": f"{label} Auto-Started",
                            "message": f"Optimal solar window is active. {label} started successfully{suffix}",
                            "tag": f"solar-{appliance}-autostart",
                        })
                        return True

                if attempt == 1:
                    await asyncio.sleep(5)

            await self._async_send_notification({
                "target_person": self._cfg(CONF_NOTIFICATION_TARGET, DEFAULT_NOTIFICATION_TARGET),
                "title": f"{label} Auto-Start Failed",
                "message": (
                    f"The optimal solar window is active, but LG ThinQ failed to start the {appliance} "
                    "after 2 attempts. Check Remote Start on the machine or start manually."
                ),
                "tag": f"solar-{appliance}-failed",
            })
            return False

    def _resolve_forecast_inputs(
        self, preferred_provider: str
    ) -> tuple[str, float | None, float | None, float | None, str | None, list[dict[str, Any]] | None]:
        """Read preferred forecast provider (Helios or Solcast) with automatic fallback."""

        def _read_helios() -> tuple[float | None, float | None, float | None, str | None, list[dict[str, Any]] | None]:
            h_today_eid = self._cfg(CONF_HELIOS_TODAY_ENTITY, DEFAULT_HELIOS_TODAY_ENTITY)
            h_today = self._read_float(h_today_eid)
            h_rem = self._read_float(self._cfg(CONF_HELIOS_REMAINING_ENTITY, DEFAULT_HELIOS_REMAINING_ENTITY))
            h_tmrw = self._read_float(self._cfg(CONF_HELIOS_TOMORROW_ENTITY, DEFAULT_HELIOS_TOMORROW_ENTITY))
            h_peak_st = self.hass.states.get(
                self._cfg(CONF_HELIOS_PEAK_TIME_ENTITY, DEFAULT_HELIOS_PEAK_TIME_ENTITY)
            )
            h_peak = h_peak_st.state if h_peak_st else None
            h_st = self.hass.states.get(h_today_eid)
            slots: list[dict[str, Any]] | None = None
            if h_st and h_st.attributes and h_st.attributes.get("hours"):
                slots = h_st.attributes.get("hours")
            else:
                pnow_st = self.hass.states.get(
                    self._cfg(CONF_HELIOS_POWER_NOW_ENTITY, DEFAULT_HELIOS_POWER_NOW_ENTITY)
                )
                if pnow_st and pnow_st.attributes and pnow_st.attributes.get("forecast"):
                    slots = pnow_st.attributes.get("forecast")
            return h_today, h_rem, h_tmrw, h_peak, slots

        def _read_solcast() -> tuple[float | None, float | None, float | None, str | None, list[dict[str, Any]] | None]:
            sc_today_eid = self._cfg(CONF_SOLCAST_TODAY_ENTITY, DEFAULT_SOLCAST_TODAY_ENTITY)
            s_today = self._read_float(sc_today_eid)
            s_rem = self._read_float(self._cfg(CONF_SOLCAST_REMAINING_ENTITY, DEFAULT_SOLCAST_REMAINING_ENTITY))
            s_tmrw = self._read_float(self._cfg(CONF_SOLCAST_TOMORROW_ENTITY, DEFAULT_SOLCAST_TOMORROW_ENTITY))
            s_peak_st = self.hass.states.get(
                self._cfg(CONF_SOLCAST_PEAK_TIME_ENTITY, DEFAULT_SOLCAST_PEAK_TIME_ENTITY)
            )
            s_peak = s_peak_st.state if s_peak_st else None
            sc_st = self.hass.states.get(sc_today_eid)
            slots = None
            if sc_st and sc_st.attributes:
                slots = sc_st.attributes.get("detailedForecast") or sc_st.attributes.get("detailedHourly")
            return s_today, s_rem, s_tmrw, s_peak, slots

        pref = preferred_provider.lower().strip()
        if pref == "solcast":
            s_data = _read_solcast()
            if s_data[0] is not None:
                return ("solcast", *s_data)
            h_data = _read_helios()
            if h_data[0] is not None:
                return ("helios", *h_data)
            return ("solcast", *s_data)

        h_data = _read_helios()
        if h_data[0] is not None:
            return ("helios", *h_data)
        s_data = _read_solcast()
        if s_data[0] is not None:
            return ("solcast", *s_data)
        return ("helios", *h_data)

    def _update_billing_cycle_and_hourly_load(
        self,
        now_local: datetime.datetime,
        grid_imp_today: float | None,
        grid_exp_today: float | None,
        solar_today: float | None,
        home_today: float | None,
        ev_wh: float | None,
        offpeak_active: bool,
        offpeak_credit_rate: float,
    ) -> None:
        bc = self.storage.data["billing_cycle"]
        read_day = int(bc.get("meter_read_day", 28))
        expected_start, expected_end = compute_billing_period_bounds(now_local, read_day)
        if bc.get("period_start") != expected_start.isoformat():
            bc["period_start"] = expected_start.isoformat()
            bc["period_end"] = expected_end.isoformat()
            bc["imported_kwh"] = 0.0
            bc["exported_kwh"] = 0.0
            bc["solar_kwh"] = 0.0
            bc["home_kwh"] = 0.0
            bc["ev_offpeak_kwh"] = 0.0
            bc["ev_onpeak_kwh"] = 0.0
            bc["ev_offpeak_credit_usd"] = 0.0
            self.storage.mark_dirty()

        day_key = now_local.date().isoformat()
        same_day = bc.get("last_day_key") == day_key

        def _accum_daily(current: float | None, last_key: str, total_key: str) -> None:
            if current is None:
                return
            prev = bc.get(last_key)
            if prev is not None:
                if same_day and current >= float(prev):
                    delta = current - float(prev)
                elif not same_day:
                    # First sample after midnight reset -> count today's reading
                    delta = current
                else:
                    delta = 0.0
                if 0.0 < delta < 100.0:
                    bc[total_key] = round(float(bc.get(total_key, 0.0)) + delta, 3)
                    self.storage.mark_dirty()
            bc[last_key] = round(current, 3)

        _accum_daily(grid_imp_today, "last_grid_imp_today", "imported_kwh")
        _accum_daily(grid_exp_today, "last_grid_exp_today", "exported_kwh")
        _accum_daily(solar_today, "last_solar_today", "solar_kwh")
        _accum_daily(home_today, "last_home_today", "home_kwh")
        bc["last_day_key"] = day_key

        # EV9 off-peak vs on-peak energy tracking
        if ev_wh is not None:
            prev_ev = bc.get("last_ev_wh")
            if prev_ev is not None and ev_wh >= float(prev_ev):
                delta_ev_kwh = (ev_wh - float(prev_ev)) / 1000.0
                if 0.0 < delta_ev_kwh < 40.0:
                    if offpeak_active:
                        bc["ev_offpeak_kwh"] = round(float(bc.get("ev_offpeak_kwh", 0.0)) + delta_ev_kwh, 3)
                        bc["ev_offpeak_credit_usd"] = round(
                            float(bc.get("ev_offpeak_credit_usd", 0.0)) + delta_ev_kwh * offpeak_credit_rate,
                            2,
                        )
                    else:
                        bc["ev_onpeak_kwh"] = round(float(bc.get("ev_onpeak_kwh", 0.0)) + delta_ev_kwh, 3)
                    self.storage.mark_dirty()
            bc["last_ev_wh"] = round(ev_wh, 1)

    async def _async_update_data(self) -> dict[str, Any]:
        """Main periodic & event-driven evaluation pass."""
        now_local = dt_util.now()
        now_ts = time.time()

        # 1. Local-first telemetry
        pv_kw, pv_src = self._read_power_kw(
            self._cfg(CONF_PV_POWER_PRIMARY, DEFAULT_PV_POWER_PRIMARY),
            self._cfg(CONF_PV_POWER_FALLBACK, DEFAULT_PV_POWER_FALLBACK),
        )
        home_kw, home_src = self._read_power_kw(
            self._cfg(CONF_HOME_POWER_PRIMARY, DEFAULT_HOME_POWER_PRIMARY),
            self._cfg(CONF_HOME_POWER_FALLBACK, DEFAULT_HOME_POWER_FALLBACK),
        )
        grid_kw, _ = self._read_power_kw(
            self._cfg(CONF_GRID_POWER_PRIMARY, DEFAULT_GRID_POWER_PRIMARY),
            self._cfg(CONF_GRID_POWER_FALLBACK, DEFAULT_GRID_POWER_FALLBACK),
        )
        batt_kw, _ = self._read_power_kw(
            self._cfg(CONF_BATTERY_POWER_PRIMARY, DEFAULT_BATTERY_POWER_PRIMARY),
            self._cfg(CONF_BATTERY_POWER_FALLBACK, DEFAULT_BATTERY_POWER_FALLBACK),
        )
        soc_pct = self._read_float(self._cfg(CONF_BATTERY_SOC_PRIMARY, DEFAULT_BATTERY_SOC_PRIMARY))
        soc_src = "local"
        if soc_pct is None:
            soc_pct = self._read_float(self._cfg(CONF_BATTERY_SOC_FALLBACK, DEFAULT_BATTERY_SOC_FALLBACK))
            soc_src = "fallback" if soc_pct is not None else "unavailable"

        grid_online = self._is_grid_online()
        ev_power_w = max(0.0, self._read_float(self._cfg(CONF_EV_POWER_ENTITY, DEFAULT_EV_POWER_ENTITY)) or 0.0)
        ev_energy_wh = self._read_energy_wh(self._cfg(CONF_EV_ENERGY_ENTITY, DEFAULT_EV_ENERGY_ENTITY))

        solar_today = self._read_float(
            self._cfg(CONF_SOLAR_GENERATED_TODAY_ENTITY, DEFAULT_SOLAR_GENERATED_TODAY_ENTITY)
        )
        home_today = self._read_float(
            self._cfg(CONF_HOME_ENERGY_DAILY_ENTITY, DEFAULT_HOME_ENERGY_DAILY_ENTITY)
        )
        grid_imp_today = self._read_float(
            self._cfg(CONF_GRID_IMPORTED_TODAY_ENTITY, DEFAULT_GRID_IMPORTED_TODAY_ENTITY)
        )
        grid_exp_today = self._read_float(
            self._cfg(CONF_GRID_EXPORTED_TODAY_ENTITY, DEFAULT_GRID_EXPORTED_TODAY_ENTITY)
        )

        # 2. Local EV9 charging pause detection (with 3-min release hysteresis, cloud-independent)
        if ev_power_w >= DEFAULT_EV_START_WATTS:
            self._last_ev_above_ts = now_ts
            if not self._ev_pause_engaged:
                self._ev_pause_engaged = True
                self.storage.data["advisor"]["ev_pause_active"] = True
                self.storage.mark_dirty()
        elif ev_power_w >= DEFAULT_EV_STOP_WATTS:
            self._last_ev_above_ts = now_ts
        elif self._ev_pause_engaged and (now_ts - self._last_ev_above_ts) >= DEFAULT_EV_STOP_HOLD_SECONDS:
            self._ev_pause_engaged = False
            self.storage.data["advisor"]["ev_pause_active"] = False
            self.storage.mark_dirty()

        ev_charging_active = ev_power_w >= DEFAULT_EV_START_WATTS

        # 3. VPP detection (Tesla flag OR May-Sep 15:00-20:00 sustained battery discharge + grid export)
        gs_st = self.hass.states.get(
            self._cfg(CONF_GRID_SERVICES_ACTIVE_ENTITY, DEFAULT_GRID_SERVICES_ACTIVE_ENTITY)
        )
        tesla_vpp = bool(gs_st and gs_st.state == "on")
        batt_discharge_kw = max(0.0, batt_kw)
        grid_export_kw = max(0.0, -grid_kw)
        in_vpp_window = 5 <= now_local.month <= 9 and 15 <= now_local.hour < 20
        vpp_sig = (
            in_vpp_window
            and batt_discharge_kw > DEFAULT_VPP_MIN_DISCHARGE_KW
            and grid_export_kw > DEFAULT_VPP_MIN_EXPORT_KW
        )
        if vpp_sig:
            if self._vpp_candidate_since is None:
                self._vpp_candidate_since = now_ts
        else:
            self._vpp_candidate_since = None
        local_vpp = bool(
            self._vpp_candidate_since is not None
            and (now_ts - self._vpp_candidate_since) >= DEFAULT_VPP_HOLD_SECONDS
        )
        vpp_active = tesla_vpp or local_vpp

        sw_st = self.hass.states.get(self._cfg(CONF_STORM_WATCH_ENTITY, DEFAULT_STORM_WATCH_ENTITY))
        storm_watch_active = bool(sw_st and sw_st.state == "on")

        # 4. Efficiency tracking (tight 49-51% SoC, >= 50 kWh throughput)
        life_chg = self._read_float(
            self._cfg(CONF_BATTERY_LIFETIME_CHARGED, DEFAULT_BATTERY_LIFETIME_CHARGED)
        )
        life_dis = self._read_float(
            self._cfg(CONF_BATTERY_LIFETIME_DISCHARGED, DEFAULT_BATTERY_LIFETIME_DISCHARGED)
        )
        eff_ledger = self.storage.data["efficiency"]
        if update_powerwall_efficiency_ledger(
            eff_ledger, soc_pct, life_chg, life_dis, now_local.isoformat()
        ):
            self.storage.mark_dirty()

        # 5. Tariff, billing cycle, hourly base load (excl. EV/laundry/DW), and daily usage tracking
        dryer_wh = self._read_energy_wh(
            self._cfg(CONF_DRYER_ENERGY_ENTITY, DEFAULT_DRYER_ENERGY_ENTITY)
        )
        washer_wh = self._read_energy_wh(
            self._cfg(CONF_WASHER_ENERGY_ENTITY, DEFAULT_WASHER_ENERGY_ENTITY)
        )
        dishwasher_wh = self._read_energy_wh(
            self._cfg(CONF_DISHWASHER_ENERGY_ENTITY, DEFAULT_DISHWASHER_ENERGY_ENTITY)
        )

        settings = self.storage.data["settings"]
        tariffs = self.storage.data["tariffs"]
        bc = self.storage.data["billing_cycle"]
        provisional_tariff = compute_tariff_metrics(
            tariffs,
            bc,
            now_local,
            daily_non_ev_kwh=sum(float(x) for x in self.storage.data["hourly_load_kwh"]),
        )
        self._update_billing_cycle_and_hourly_load(
            now_local,
            grid_imp_today,
            grid_exp_today,
            solar_today,
            home_today,
            ev_energy_wh,
            provisional_tariff["ev_offpeak_active"],
            provisional_tariff["ev_offpeak_credit_rate"],
        )
        daily_usage_summary, du_dirty = update_daily_usage_and_hourly_base(
            self.storage.data,
            now_local,
            home_today=home_today,
            ev_wh=ev_energy_wh,
            dryer_wh=dryer_wh,
            washer_wh=washer_wh,
            dishwasher_wh=dishwasher_wh,
        )
        if du_dirty:
            self.storage.mark_dirty()
        tariff_data = compute_tariff_metrics(
            tariffs,
            bc,
            now_local,
            daily_non_ev_kwh=sum(float(x) for x in self.storage.data["hourly_load_kwh"]),
        )

        # 6. Appliance cycle kWh & duration learning
        now_epoch = now_ts
        app_ledger = self.storage.data["appliances"]
        for name, energy_wh in (
            ("dryer", dryer_wh),
            ("washer", washer_wh),
            ("dishwasher", dishwasher_wh),
        ):
            if update_appliance_cycle_ledger(
                app_ledger,
                name,
                self._is_appliance_active(name),
                energy_wh,
                now_epoch,
            ):
                self.storage.mark_dirty()

        # 7. Forecast curve calibration & optimal window analysis (Helios primary, Solcast fallback)
        preferred_provider = str(
            self._cfg(
                CONF_FORECAST_PROVIDER,
                settings.get("forecast_provider", DEFAULT_FORECAST_PROVIDER),
            )
        )
        (
            active_provider,
            raw_today,
            raw_rem,
            raw_tmrw,
            peak_fallback,
            detailed_slots,
        ) = self._resolve_forecast_inputs(preferred_provider)

        if active_provider == "helios":
            cal_state = self.storage.data.setdefault(
                "helios_calibration",
                {"ratio": DEFAULT_HELIOS_CALIBRATION_RATIO, "samples": 0},
            )
            default_ratio = DEFAULT_HELIOS_CALIBRATION_RATIO
        else:
            cal_state = self.storage.data["solcast_calibration"]
            default_ratio = 0.85

        if update_forecast_calibration(
            cal_state, now_local, raw_today, solar_today, default_ratio=default_ratio
        ):
            self.storage.mark_dirty()

        forecast_data = analyze_forecast_curve(
            now_local=now_local,
            detailed_slots=detailed_slots,
            raw_today_kwh=raw_today,
            raw_remaining_kwh=raw_rem,
            raw_tomorrow_kwh=raw_tmrw,
            actual_solar_today_kwh=solar_today,
            peak_time_fallback=peak_fallback,
            hourly_load_kwh=self.storage.data["hourly_load_kwh"],
            calibration_ratio=float(cal_state.get("ratio", default_ratio)),
            calibrate_enabled=bool(
                settings.get(
                    "calibrate_solar_forecast",
                    settings.get("calibrate_solcast_forecast", active_provider == "solcast"),
                )
            ),
            appliance_avg_kwh={
                k: float(v.get("avg_kwh", 1.0)) for k, v in app_ledger.items()
            },
            import_rate=tariff_data["import_rate"],
            effective_export_rate=tariff_data["effective_export_rate"],
            forecast_provider=active_provider,
        )

        # 8. Financial Powerwall mode evaluation & guarded actuation
        op_mode_eid = self._cfg(CONF_BATTERY_OPERATION_MODE, DEFAULT_BATTERY_OPERATION_MODE)
        op_mode_st = self.hass.states.get(op_mode_eid)
        current_mode = op_mode_st.state if op_mode_st and op_mode_st.state not in ("unknown", "unavailable") else None

        ac_eff_pct = float(
            eff_ledger.get("ac_efficiency_override_pct")
            or eff_ledger.get("ac_effective_efficiency_pct", 89.0)
        )
        strategy = evaluate_powerwall_strategy(
            grid_online=grid_online,
            storm_watch_active=storm_watch_active,
            vpp_active=vpp_active,
            ev_pause_active=bool(settings.get("pause_powerwall_for_ev", True)) and self._ev_pause_engaged,
            auto_optimize_enabled=bool(settings.get("auto_optimize_powerwall", True)),
            current_mode=current_mode,
            import_rate=tariff_data["import_rate"],
            effective_export_rate=tariff_data["effective_export_rate"],
            ac_efficiency_pct=ac_eff_pct,
            billing_regime=tariff_data["billing_regime"],
            last_mode_change_ts=float(self.storage.data["advisor"].get("last_mode_change_ts", 0.0)),
            now_ts=now_ts,
        )

        if self.actuation_enabled and strategy.get("should_switch") and strategy.get("target_mode"):
            if strategy.get("disable_grid_charge"):
                gc_eid = self._cfg(CONF_BATTERY_GRID_CHARGE_SWITCH, DEFAULT_BATTERY_GRID_CHARGE_SWITCH)
                if self.hass.states.get(gc_eid) and self.hass.states.get(gc_eid).state == "on":
                    await self.hass.services.async_call(
                        "switch", "turn_off", {"entity_id": gc_eid}, blocking=False
                    )
            await self.hass.services.async_call(
                "select",
                "select_option",
                {"entity_id": op_mode_eid, "option": strategy["target_mode"]},
                blocking=False,
            )
            self.storage.data["advisor"]["last_mode_change_ts"] = now_ts
            self.storage.data["advisor"]["last_applied_mode"] = strategy["target_mode"]
            self.storage.mark_dirty()

        # 9. EV on-peak charging warning (13:00 - 21:00 daily; once/day)
        ev_onpeak_warning = ev_charging_active and not tariff_data["ev_offpeak_active"]
        today_iso = now_local.date().isoformat()
        if (
            self.actuation_enabled
            and ev_onpeak_warning
            and self._ev_onpeak_notified_date != today_iso
        ):
            self._ev_onpeak_notified_date = today_iso
            await self._async_send_notification({
                "target_person": "myles",
                "title": "EV9 Charging During On-Peak",
                "message": (
                    "EV9 is charging between 1 PM and 9 PM. Wait until 9 PM to earn the "
                    f"${tariff_data['ev_offpeak_credit_rate']:.2f}/kWh MA EV Off-Peak credit."
                ),
                "tag": TAG_EV_ON_PEAK,
                "notification_icon": "mdi:ev-station",
            })

        # 10. Once-daily solar advisor notification (after 05:30, before window ends)
        win_end_dt = forecast_data.get("window_end_dt")
        before_win_end = win_end_dt is None or now_local < win_end_dt
        has_useful_surplus = (
            forecast_data["possible_dishwasher_loads"] > 0
            or forecast_data["possible_laundry_loads"] > 0
            or forecast_data["possible_dryer_loads"] > 0
        )
        if (
            self.actuation_enabled
            and settings.get("daily_advisor_notifications", True)
            and grid_online
            and (now_local.hour > 5 or (now_local.hour == 5 and now_local.minute >= 30))
            and before_win_end
            and has_useful_surplus
            and self.storage.data["advisor"].get("last_notification_date") != today_iso
        ):
            self.storage.data["advisor"]["last_notification_date"] = today_iso
            self.storage.mark_dirty()
            self.hass.async_create_task(
                self._async_send_notification(
                    format_daily_advisor_payload(
                        forecast_data=forecast_data,
                        ev_charging=ev_charging_active,
                        washer_remote_ready=self._is_remote_start_on("washer"),
                        washer_active=self._is_appliance_active("washer"),
                        dryer_remote_ready=self._is_remote_start_on("dryer"),
                        dryer_active=self._is_appliance_active("dryer"),
                        powerwall_strategy=strategy["label"],
                        target_person=self._cfg(CONF_NOTIFICATION_TARGET, DEFAULT_NOTIFICATION_TARGET),
                    )
                )
            )

        # 11. Strict appliance auto-start (Washer & Dryer)
        if self.actuation_enabled:
            for app_name, toggle_key in (
                ("dryer", "auto_start_dryer"),
                ("washer", "auto_start_washer"),
            ):
                rec = app_ledger[app_name]
                ok, _reason = should_auto_start_appliance(
                    enabled=bool(settings.get(toggle_key, True)),
                    grid_online=grid_online,
                    remote_start_on=self._is_remote_start_on(app_name),
                    is_active=self._is_appliance_active(app_name),
                    ev_charging=ev_charging_active,
                    now_local=now_local,
                    window_start_dt=forecast_data.get("window_start_dt"),
                    window_end_dt=forecast_data.get("window_end_dt"),
                    sunset_dt=forecast_data.get("sunset_dt"),
                    window_active=bool(forecast_data.get("window_active")),
                    live_pv_kw=max(0.0, pv_kw),
                    home_load_kw=max(0.0, home_kw),
                    daytime_surplus_remaining_kwh=float(forecast_data["daytime_surplus_remaining_kwh"]),
                    cycle_avg_kwh=float(rec.get("avg_kwh", 1.0)),
                    cycle_avg_min=float(rec.get("avg_min", 45.0)),
                )
                if ok and not self._appliance_lock.locked():
                    self.hass.async_create_task(self.async_verified_start_appliance(app_name))

        # Periodic storage flush (every 5 minutes when dirty)
        if (now_ts - self._last_save_ts) >= 300:
            await self.storage.async_save(force=False)
            self._last_save_ts = now_ts

        return {
            "telemetry": {
                "pv_kw": round(max(0.0, pv_kw), 3),
                "pv_source": pv_src,
                "home_kw": round(max(0.0, home_kw), 3),
                "home_source": home_src,
                "grid_kw": round(grid_kw, 3),
                "battery_kw": round(batt_kw, 3),
                "battery_soc": round(soc_pct, 1) if soc_pct is not None else None,
                "battery_soc_source": soc_src,
                "ev_power_w": round(ev_power_w, 1),
                "grid_online": grid_online,
            },
            "tariff": tariff_data,
            "tariffs_meta": dict(tariffs),
            "billing_cycle": dict(bc),
            "efficiency": {
                "dc_pack_efficiency_pct": float(eff_ledger.get("dc_pack_efficiency_pct", 95.7)),
                "ac_effective_efficiency_pct": round(ac_eff_pct, 1),
                "idle_tare_w": float(eff_ledger.get("idle_tare_w", 32.0)),
                "samples": int(eff_ledger.get("samples", 0)),
                "last_updated": eff_ledger.get("last_updated"),
            },
            "forecast": forecast_data,
            "daily_usage": daily_usage_summary,
            "appliances": {
                k: {
                    "avg_kwh": float(v.get("avg_kwh", 0.0)),
                    "avg_min": float(v.get("avg_min", 0.0)),
                    "cycles": int(v.get("cycles", 0)),
                    "active": self._is_appliance_active(k),
                    "remote_start": self._is_remote_start_on(k) if k in ("washer", "dryer") else False,
                }
                for k, v in app_ledger.items()
            },
            "strategy": strategy,
            "vpp_event_active": vpp_active,
            "storm_watch_active": storm_watch_active,
            "ev_charging_active": ev_charging_active,
            "ev_pause_engaged": self._ev_pause_engaged,
            "ev_charging_on_peak_warning": ev_onpeak_warning,
        }
