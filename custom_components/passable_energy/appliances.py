"""Appliance cycle learning, advisor notification, and strict solar auto-start gating."""

from __future__ import annotations

import datetime
import logging
from typing import Any

from .const import (
    DEFAULT_DISHWASHER_MIN_VALID_KWH,
    DEFAULT_DRYER_MIN_VALID_KWH,
    DEFAULT_WASHER_MIN_VALID_KWH,
    TAG_DAILY_ADVISOR,
    TAG_LG_INSTRUCTIONS,
)

_LOGGER = logging.getLogger(__name__)

MIN_VALID_KWH = {
    "dryer": DEFAULT_DRYER_MIN_VALID_KWH,
    "washer": DEFAULT_WASHER_MIN_VALID_KWH,
    "dishwasher": DEFAULT_DISHWASHER_MIN_VALID_KWH,
}


def update_appliance_cycle_ledger(
    appliances_ledger: dict[str, Any],
    appliance: str,
    is_active: bool,
    energy_wh: float | None,
    now_ts: float,
    alpha: float = 0.20,
) -> bool:
    """Track start/end of a single appliance cycle and update kWh & duration EMAs.

    Returns True if ledger changed.
    """
    rec = appliances_ledger.get(appliance)
    if not isinstance(rec, dict) or energy_wh is None:
        return False

    start_wh = rec.get("active_start_wh")
    start_ts = rec.get("active_start_ts")

    if is_active and start_wh is None:
        rec["active_start_wh"] = round(energy_wh, 1)
        rec["active_start_ts"] = now_ts
        return True

    if not is_active and start_wh is not None:
        cycle_kwh = max(0.0, (energy_wh - float(start_wh)) / 1000.0)
        cycle_min = max(0.0, (now_ts - float(start_ts or now_ts)) / 60.0)
        rec["active_start_wh"] = None
        rec["active_start_ts"] = None

        min_kwh = MIN_VALID_KWH.get(appliance, 0.1)
        if cycle_kwh >= min_kwh and 5.0 <= cycle_min <= 420.0:
            prev_kwh = float(rec.get("avg_kwh", cycle_kwh))
            prev_min = float(rec.get("avg_min", cycle_min))
            rec["avg_kwh"] = round(alpha * cycle_kwh + (1.0 - alpha) * prev_kwh, 3)
            rec["avg_min"] = round(alpha * cycle_min + (1.0 - alpha) * prev_min, 1)
            rec["cycles"] = int(rec.get("cycles", 0)) + 1
            rec["last_cycle_kwh"] = round(cycle_kwh, 3)
            rec["last_cycle_min"] = round(cycle_min, 1)
        return True

    return False


def should_auto_start_appliance(
    *,
    enabled: bool,
    grid_online: bool,
    remote_start_on: bool,
    is_active: bool,
    ev_charging: bool,
    now_local: datetime.datetime,
    window_start_dt: datetime.datetime | None,
    window_end_dt: datetime.datetime | None,
    sunset_dt: datetime.datetime | None,
    window_active: bool,
    live_pv_kw: float,
    home_load_kw: float,
    daytime_surplus_remaining_kwh: float,
    cycle_avg_kwh: float,
    cycle_avg_min: float,
) -> tuple[bool, str]:
    """Strict auto-start gate fixing the premature early-morning trigger bug."""
    if not enabled:
        return False, "auto_start_disabled"
    if not grid_online:
        return False, "grid_offline"
    if not remote_start_on:
        return False, "remote_start_off"
    if is_active:
        return False, "already_running"
    if ev_charging:
        return False, "ev_charging_active"

    if window_active:
        return True, "inside_optimal_window"

    # Secondary late-day path ONLY after optimal window has already started,
    # with enough daylight left to finish and strong live PV headroom.
    if window_start_dt is not None and now_local >= window_start_dt:
        finish_dt = now_local + datetime.timedelta(minutes=max(20.0, cycle_avg_min))
        before_sunset = sunset_dt is None or finish_dt <= sunset_dt
        in_post_peak = window_end_dt is None or now_local >= window_start_dt
        if (
            in_post_peak
            and before_sunset
            and daytime_surplus_remaining_kwh >= cycle_avg_kwh
            and live_pv_kw >= (home_load_kw + 0.5)
        ):
            return True, "post_window_live_pv_surplus"

    return False, "waiting_for_optimal_window"


def format_lg_instructions_payload(target_person: str = "all") -> dict[str, Any]:
    """Return updated WM3900HWA / DLEX3900W dial-first Remote Start instructions."""
    return {
        "target_person": target_person,
        "title": "LG 3900 Series Remote Start",
        "message": (
            "To prepare your WM3900HWA washer or DLEX3900W dryer for solar auto-start "
            "with a specific cycle:\n\n"
            "1. Load the drum, add detergent/sheets, and <b>close the door securely</b>.\n"
            "2. Press <b>Power</b> to turn the machine on.\n"
            "3. <b>Turn the cycle dial to your desired mode</b> (e.g. Heavy Duty, Delicates, Towels) "
            "and adjust any temp/spin/dry options <i>before</i> enabling Remote Start.\n"
            "4. Press and hold <b>*Remote Start</b> for <b>3 seconds</b> until the indicator LED illuminates.\n"
            "5. Do <b>NOT</b> touch the dial or press Start/Pause afterward.\n\n"
            "Note: LG's ThinQ Connect API cannot pick cycles from Home Assistant, so step 3 locks in your chosen cycle. "
            "The house will start it automatically once the optimal solar window opens."
        ),
        "tag": TAG_LG_INSTRUCTIONS,
        "actions": [{"action": "DISMISS_LG_INSTRUCTIONS", "title": "Got it"}],
    }


def format_daily_advisor_payload(
    *,
    forecast_data: dict[str, Any],
    ev_charging: bool,
    washer_remote_ready: bool,
    washer_active: bool,
    dryer_remote_ready: bool,
    dryer_active: bool,
    powerwall_strategy: str,
    target_person: str = "all",
) -> dict[str, Any]:
    """Format the concise once-daily Solar Surplus & Appliance Window notification."""
    win_start = forecast_data.get("window_start_dt")
    win_end = forecast_data.get("window_end_dt")
    start_str = win_start.strftime("%I:%M %p").lstrip("0") if hasattr(win_start, "strftime") else "TBD"
    end_str = win_end.strftime("%I:%M %p").lstrip("0") if hasattr(win_end, "strftime") else "TBD"

    surplus = float(forecast_data.get("daytime_surplus_remaining_kwh", 0.0))
    laundry = int(forecast_data.get("possible_laundry_loads", 0))
    dryer = int(forecast_data.get("possible_dryer_loads", 0))
    washer = int(forecast_data.get("possible_washer_loads", 0))
    dw = int(forecast_data.get("possible_dishwasher_loads", 0))
    laundry_kwh = float(forecast_data.get("laundry_pair_kwh", 2.75))
    dryer_kwh = float(forecast_data.get("dryer_cycle_kwh", 2.5))
    washer_kwh = float(forecast_data.get("washer_cycle_kwh", 0.25))
    dw_kwh = float(forecast_data.get("dishwasher_cycle_kwh", 0.94))
    laundry_save = float(forecast_data.get("laundry_shift_savings_usd", 0.0))
    dw_save = float(forecast_data.get("dishwasher_shift_savings_usd", 0.0))

    lines: list[str] = []
    if laundry > 0:
        cap = "3+" if laundry > 3 else str(laundry)
        save_note = f", saves ~${laundry_save:.2f}/pair" if laundry_save >= 0.02 else ""
        lines.append(f"{cap}x Full Laundry (Wash + Dry, ~{laundry_kwh:.1f} kWh/pair{save_note})")
    else:
        if dryer > 0:
            lines.append(f"{min(dryer, 3)}x Dryer (~{dryer_kwh:.1f} kWh/load)")
        if washer > 0:
            lines.append(f"{min(washer, 3)}x Washer (~{washer_kwh:.2f} kWh/load)")
    if dw > 0:
        cap_dw = "3+" if dw > 3 else str(dw)
        dw_save_note = f", saves ~${dw_save:.2f}/load" if dw_save >= 0.02 else ""
        lines.append(f"{cap_dw}x Dishwasher (~{dw_kwh:.1f} kWh/load{dw_save_note})")

    body = (
        f"<b>Daytime Surplus:</b> +{surplus:.1f} kWh "
        f"(calibrated {forecast_data.get('calibrated_today_kwh', 0.0):.1f} kWh today)\n"
        f"<b>Best Window:</b> {start_str} - {end_str}\n"
        f"<b>PW3 Strategy:</b> {powerwall_strategy}"
    )
    if lines:
        body += "\n\n<b>Recommended Loads:</b>\n• " + "\n• ".join(lines)
    if ev_charging:
        body += "\n\n⚠️ EV9 charging pauses appliance auto-start until complete."

    actions: list[dict[str, str]] = []
    if washer_remote_ready and not washer_active:
        actions.append({"action": "START_WASHER_SOLAR", "title": "Start Washer Now"})
    if dryer_remote_ready and not dryer_active:
        actions.append({"action": "START_DRYER_SOLAR", "title": "Start Dryer Now"})
    actions.extend([
        {"action": "SHOW_LG_REMOTE_INSTRUCTIONS", "title": "How to Auto-Start"},
        {"action": "SOLAR_REMINDER_DISMISS", "title": "Got it"},
    ])

    return {
        "target_person": target_person,
        "title": "Solar Surplus Window Ahead",
        "message": body,
        "tag": TAG_DAILY_ADVISOR,
        "click_url": "/dashboard-home/solar-stats",
        "notification_icon": "mdi:solar-power",
        "actions": actions,
    }
