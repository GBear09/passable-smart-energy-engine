"""Persistent .storage ledger for Passable Smart Energy Engine."""

from __future__ import annotations

import copy
import datetime
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    DEFAULT_AC_EFFECTIVE_EFFICIENCY_PCT,
    DEFAULT_BASIC_SERVICE_RATE,
    DEFAULT_CUSTOMER_CHARGE_USD,
    DEFAULT_DC_PACK_EFFICIENCY_PCT,
    DEFAULT_DELIVERY_RATE,
    DEFAULT_DELIVERY_RIDERS,
    DEFAULT_DISHWASHER_CYCLE_KWH,
    DEFAULT_DISHWASHER_CYCLE_MIN,
    DEFAULT_DRYER_CYCLE_KWH,
    DEFAULT_DRYER_CYCLE_MIN,
    DEFAULT_FORECAST_PROVIDER,
    DEFAULT_HELIOS_CALIBRATION_RATIO,
    DEFAULT_HOURLY_LOAD_KWH,
    DEFAULT_IDLE_TARE_W,
    DEFAULT_LAUNDRY_DAY_DAILY_KWH,
    DEFAULT_METER_READ_DAY,
    DEFAULT_NON_LAUNDRY_DAY_DAILY_KWH,
    DEFAULT_SOLCAST_CALIBRATION_RATIO,
    DEFAULT_SUPPLY_RATE,
    DEFAULT_SUPPLY_TERM,
    DEFAULT_TYPICAL_NON_EV_DAILY_KWH,
    DEFAULT_WASHER_CYCLE_KWH,
    DEFAULT_WASHER_CYCLE_MIN,
    STORAGE_KEY,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)


def compute_billing_period_bounds(
    now_local: datetime.datetime, meter_read_day: int
) -> tuple[datetime.date, datetime.date]:
    """Return (cycle_start, cycle_end) inclusive-exclusive dates anchored to meter_read_day."""
    day_anchor = max(1, min(28, int(meter_read_day)))
    today = now_local.date()
    if today.day >= day_anchor:
        start = today.replace(day=day_anchor)
        if today.month == 12:
            end = datetime.date(today.year + 1, 1, day_anchor)
        else:
            end = datetime.date(today.year, today.month + 1, day_anchor)
    else:
        if today.month == 1:
            start = datetime.date(today.year - 1, 12, day_anchor)
        else:
            start = datetime.date(today.year, today.month - 1, day_anchor)
        end = today.replace(day=day_anchor)
    return start, end


def get_default_ledger(now_local: datetime.datetime | None = None) -> dict[str, Any]:
    """Return a fresh, seeded persistent ledger."""
    ref = now_local or datetime.datetime.now(datetime.timezone.utc)
    cycle_start, cycle_end = compute_billing_period_bounds(ref, DEFAULT_METER_READ_DAY)
    return {
        "seeded_from_ha": False,
        "hourly_load_kwh": list(DEFAULT_HOURLY_LOAD_KWH),
        "hourly_tracker": {
            "hour_key": None,
            "start_home_kwh": None,
            "start_ev_wh": None,
            "start_dryer_wh": None,
            "start_washer_wh": None,
            "start_dishwasher_wh": None,
        },
        "daily_usage": {
            "typical_non_ev_kwh": DEFAULT_TYPICAL_NON_EV_DAILY_KWH,
            "laundry_day_kwh": DEFAULT_LAUNDRY_DAY_DAILY_KWH,
            "non_laundry_day_kwh": DEFAULT_NON_LAUNDRY_DAY_DAILY_KWH,
            "samples_total": 0,
            "samples_laundry": 0,
            "samples_non_laundry": 0,
            "day_key": None,
            "day_start_ev_wh": None,
            "day_start_dryer_wh": None,
            "day_start_washer_wh": None,
            "day_start_dishwasher_wh": None,
            "day_last_home_kwh": None,
            "day_last_ev_kwh": 0.0,
            "day_last_dryer_kwh": 0.0,
            "day_last_washer_kwh": 0.0,
            "day_last_dishwasher_kwh": 0.0,
            "last_completed_day": None,
            "last_day_type": None,
            "base_profile_migrated_v2": False,
        },
        "helios_calibration": {
            "ratio": DEFAULT_HELIOS_CALIBRATION_RATIO,
            "morning_forecast_kwh": None,
            "morning_forecast_date": None,
            "samples": 0,
            "last_actual_kwh": None,
            "last_forecast_kwh": None,
            "last_updated": None,
        },
        "solcast_calibration": {
            "ratio": DEFAULT_SOLCAST_CALIBRATION_RATIO,
            "morning_forecast_kwh": None,
            "morning_forecast_date": None,
            "samples": 0,
            "last_actual_kwh": None,
            "last_forecast_kwh": None,
            "last_updated": None,
        },
        "appliances": {
            "dryer": {
                "avg_kwh": DEFAULT_DRYER_CYCLE_KWH,
                "avg_min": DEFAULT_DRYER_CYCLE_MIN,
                "cycles": 0,
                "active_start_wh": None,
                "active_start_ts": None,
                "last_cycle_kwh": None,
                "last_cycle_min": None,
            },
            "washer": {
                "avg_kwh": DEFAULT_WASHER_CYCLE_KWH,
                "avg_min": DEFAULT_WASHER_CYCLE_MIN,
                "cycles": 0,
                "active_start_wh": None,
                "active_start_ts": None,
                "last_cycle_kwh": None,
                "last_cycle_min": None,
            },
            "dishwasher": {
                "avg_kwh": DEFAULT_DISHWASHER_CYCLE_KWH,
                "avg_min": DEFAULT_DISHWASHER_CYCLE_MIN,
                "cycles": 0,
                "active_start_wh": None,
                "active_start_ts": None,
                "last_cycle_kwh": None,
                "last_cycle_min": None,
            },
        },
        "billing_cycle": {
            "period_start": cycle_start.isoformat(),
            "period_end": cycle_end.isoformat(),
            "meter_read_day": DEFAULT_METER_READ_DAY,
            "imported_kwh": 0.0,
            "exported_kwh": 0.0,
            "solar_kwh": 0.0,
            "home_kwh": 0.0,
            "ev_offpeak_kwh": 0.0,
            "ev_onpeak_kwh": 0.0,
            "ev_offpeak_credit_usd": 0.0,
            "last_grid_imp_today": None,
            "last_grid_exp_today": None,
            "last_solar_today": None,
            "last_home_today": None,
            "last_ev_wh": None,
            "last_day_key": None,
        },
        "efficiency": {
            "dc_baseline_charged_kwh": None,
            "dc_baseline_discharged_kwh": None,
            "dc_pack_efficiency_pct": DEFAULT_DC_PACK_EFFICIENCY_PCT,
            "ac_effective_efficiency_pct": DEFAULT_AC_EFFECTIVE_EFFICIENCY_PCT,
            "ac_efficiency_override_pct": DEFAULT_AC_EFFECTIVE_EFFICIENCY_PCT,
            "idle_tare_w": DEFAULT_IDLE_TARE_W,
            "samples": 0,
            "last_updated": None,
        },
        "tariffs": {
            "supply_rate": DEFAULT_SUPPLY_RATE,
            "delivery_rate": DEFAULT_DELIVERY_RATE,
            "basic_service_rate": DEFAULT_BASIC_SERVICE_RATE,
            "customer_charge_usd": DEFAULT_CUSTOMER_CHARGE_USD,
            "delivery_riders": dict(DEFAULT_DELIVERY_RIDERS),
            "supply_provider": "Amesbury Community Choice (First Point Power)",
            "supply_term": DEFAULT_SUPPLY_TERM,
            "last_rate_check": None,
            "last_rate_source_status": "seeded_from_bill",
        },
        "settings": {
            "auto_optimize_powerwall": True,
            "pause_powerwall_for_ev": True,
            "calibrate_solar_forecast": False,
            "daily_advisor_notifications": True,
            "auto_start_washer": True,
            "auto_start_dryer": True,
            "auto_update_rates": True,
            "supply_mode": "municipal_fixed",
            "forecast_provider": DEFAULT_FORECAST_PROVIDER,
        },
        "advisor": {
            "last_notification_date": None,
            "last_mode_change_ts": 0.0,
            "last_applied_mode": None,
            "ev_pause_active": False,
        },
    }


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge saved storage values onto default schema."""
    merged = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = copy.deepcopy(v)
    return merged


class EnergyStorage:
    """Wrapper around Home Assistant Store for Passable Smart Energy Engine."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self.data: dict[str, Any] = get_default_ledger()
        self._dirty = False

    async def async_load(self, now_local: datetime.datetime | None = None) -> dict[str, Any]:
        """Load ledger from .storage and merge onto current defaults."""
        defaults = get_default_ledger(now_local)
        loaded = await self._store.async_load()
        if isinstance(loaded, dict):
            self.data = _deep_merge(defaults, loaded)
            # Ensure hourly_load_kwh always has exactly 24 numeric entries
            bins = self.data.get("hourly_load_kwh")
            if not isinstance(bins, list) or len(bins) != 24:
                self.data["hourly_load_kwh"] = list(DEFAULT_HOURLY_LOAD_KWH)
            du = self.data.setdefault("daily_usage", {})
            if not du.get("base_profile_migrated_v2"):
                self.data["hourly_load_kwh"] = list(DEFAULT_HOURLY_LOAD_KWH)
                du["base_profile_migrated_v2"] = True
                self._dirty = True
            loaded_settings = loaded.get("settings") if isinstance(loaded.get("settings"), dict) else {}
            settings = self.data.setdefault("settings", {})
            if "calibrate_solcast_forecast" in loaded_settings and "calibrate_solar_forecast" not in loaded_settings:
                settings["calibrate_solar_forecast"] = bool(loaded_settings["calibrate_solcast_forecast"])
                settings.pop("calibrate_solcast_forecast", None)
                self._dirty = True
            elif "calibrate_solcast_forecast" in settings:
                settings.pop("calibrate_solcast_forecast", None)
                self._dirty = True
        else:
            defaults["daily_usage"]["base_profile_migrated_v2"] = True
            self.data = defaults
            self._dirty = True
        return self.data

    def mark_dirty(self) -> None:
        """Flag in-memory changes to be saved on next flush."""
        self._dirty = True

    async def async_save(self, force: bool = False) -> None:
        """Persist ledger to disk if dirty or forced."""
        if not self._dirty and not force:
            return
        await self._store.async_save(self.data)
        self._dirty = False

    def seed_from_existing_ha_states(self, hass: HomeAssistant) -> bool:
        """One-time migration of learned EMAs and lifetime baselines from legacy HA entities."""
        if self.data.get("seeded_from_ha"):
            return False

        def _read_float(entity_id: str) -> float | None:
            st = hass.states.get(entity_id)
            if not st or st.state in ("unknown", "unavailable", "none", ""):
                return None
            try:
                return float(st.state)
            except (TypeError, ValueError):
                return None

        dryer_kwh = _read_float("input_number.avg_dryer_cycle_kwh")
        if dryer_kwh is not None and 0.5 <= dryer_kwh <= 10.0:
            self.data["appliances"]["dryer"]["avg_kwh"] = round(dryer_kwh, 3)

        washer_kwh = _read_float("input_number.avg_washer_cycle_kwh")
        if washer_kwh is not None and 0.05 <= washer_kwh <= 2.5:
            self.data["appliances"]["washer"]["avg_kwh"] = round(washer_kwh, 3)

        dishwasher_kwh = _read_float("input_number.avg_dishwasher_cycle_kwh")
        if dishwasher_kwh is not None and 0.2 <= dishwasher_kwh <= 4.0:
            self.data["appliances"]["dishwasher"]["avg_kwh"] = round(dishwasher_kwh, 3)

        dc_eff = _read_float("input_number.powerwall_rolling_efficiency")
        if dc_eff is not None and 75.0 <= dc_eff <= 99.5:
            self.data["efficiency"]["dc_pack_efficiency_pct"] = round(dc_eff, 1)

        life_chg = _read_float("sensor.powerwall_lifetime_charged")
        life_dis = _read_float("sensor.powerwall_lifetime_discharged")
        if life_chg is not None and life_dis is not None:
            self.data["efficiency"]["dc_baseline_charged_kwh"] = round(life_chg, 3)
            self.data["efficiency"]["dc_baseline_discharged_kwh"] = round(life_dis, 3)

        self.data["seeded_from_ha"] = True
        self._dirty = True
        _LOGGER.info("Passable Smart Energy Engine: Seeded initial ledger from existing HA states.")
        return True
