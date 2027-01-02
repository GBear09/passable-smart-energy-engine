"""Solar forecast curve calibration, surplus math, and optimal window solver."""

from __future__ import annotations

import datetime
import math
from typing import Any

from .const import (
    DEFAULT_DISHWASHER_CYCLE_KWH,
    DEFAULT_DRYER_CYCLE_KWH,
    DEFAULT_HOURLY_LOAD_KWH,
    DEFAULT_SOLCAST_CALIBRATION_RATIO,
    DEFAULT_WASHER_CYCLE_KWH,
    SOLCAST_CALIBRATION_MAX,
    SOLCAST_CALIBRATION_MIN,
    SOLCAST_MIN_FORECAST_FOR_CAL_KWH,
)


def _parse_iso_dt(value: Any, tz: datetime.tzinfo | None = None) -> datetime.datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        dt = value
    else:
        raw = str(value).strip()
        if not raw or raw in ("unknown", "unavailable", "none"):
            return None
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            dt = datetime.datetime.fromisoformat(raw)
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz or datetime.timezone.utc)
    if tz is not None:
        return dt.astimezone(tz)
    return dt


def update_forecast_calibration(
    cal_state: dict[str, Any],
    now_local: datetime.datetime,
    raw_today_kwh: float | None,
    actual_solar_today_kwh: float | None,
    default_ratio: float = DEFAULT_SOLCAST_CALIBRATION_RATIO,
) -> bool:
    """Capture morning solar forecast and update rolling roof-calibration EMA once per day."""
    today_key = now_local.date().isoformat()
    changed = False

    # Capture morning baseline forecast (05:00 - 09:00 local) once per day
    if (
        5 <= now_local.hour < 9
        and cal_state.get("morning_forecast_date") != today_key
        and raw_today_kwh is not None
        and raw_today_kwh >= 0.5
    ):
        cal_state["morning_forecast_kwh"] = round(raw_today_kwh, 3)
        cal_state["morning_forecast_date"] = today_key
        changed = True

    # After 18:30 local (post-sunset in MA winter; conservative sunset update at 21:00)
    if (
        now_local.hour >= 21
        and cal_state.get("morning_forecast_date") == today_key
        and cal_state.get("last_updated_date") != today_key
        and actual_solar_today_kwh is not None
    ):
        m_fc = cal_state.get("morning_forecast_kwh")
        if m_fc is not None and float(m_fc) >= SOLCAST_MIN_FORECAST_FOR_CAL_KWH:
            observed = max(
                SOLCAST_CALIBRATION_MIN,
                min(SOLCAST_CALIBRATION_MAX, actual_solar_today_kwh / float(m_fc)),
            )
            prev = float(cal_state.get("ratio", default_ratio))
            alpha = 0.15
            new_ratio = round(
                max(
                    SOLCAST_CALIBRATION_MIN,
                    min(SOLCAST_CALIBRATION_MAX, alpha * observed + (1.0 - alpha) * prev),
                ),
                3,
            )
            cal_state["ratio"] = new_ratio
            cal_state["samples"] = int(cal_state.get("samples", 0)) + 1
            cal_state["last_actual_kwh"] = round(actual_solar_today_kwh, 2)
            cal_state["last_forecast_kwh"] = round(float(m_fc), 2)
            cal_state["last_updated"] = now_local.isoformat()
            cal_state["last_updated_date"] = today_key
            changed = True

    return changed


def analyze_forecast_curve(
    *,
    now_local: datetime.datetime,
    detailed_slots: list[dict[str, Any]] | None,
    raw_today_kwh: float | None,
    raw_remaining_kwh: float | None,
    raw_tomorrow_kwh: float | None,
    actual_solar_today_kwh: float | None,
    peak_time_fallback: str | None,
    hourly_load_kwh: list[float] | None,
    calibration_ratio: float,
    calibrate_enabled: bool,
    appliance_avg_kwh: dict[str, float] | None = None,
    import_rate: float = 0.41166,
    effective_export_rate: float | None = None,
    forecast_provider: str = "solcast",
) -> dict[str, Any]:
    """Compute calibrated solar totals, dynamic optimal appliance window, and load capacity."""
    tz = now_local.tzinfo or datetime.timezone.utc
    factor = (
        max(SOLCAST_CALIBRATION_MIN, min(SOLCAST_CALIBRATION_MAX, float(calibration_ratio)))
        if calibrate_enabled
        else 1.0
    )
    bins = (
        hourly_load_kwh
        if isinstance(hourly_load_kwh, list) and len(hourly_load_kwh) == 24
        else list(DEFAULT_HOURLY_LOAD_KWH)
    )
    app_kwh = appliance_avg_kwh or {}
    dryer_kwh = max(0.1, float(app_kwh.get("dryer", DEFAULT_DRYER_CYCLE_KWH)))
    washer_kwh = max(0.05, float(app_kwh.get("washer", DEFAULT_WASHER_CYCLE_KWH)))
    dishwasher_kwh = max(0.1, float(app_kwh.get("dishwasher", DEFAULT_DISHWASHER_CYCLE_KWH)))
    laundry_pair_kwh = dryer_kwh + washer_kwh

    today_date = now_local.date()
    parsed_slots: list[dict[str, Any]] = []
    used_hourly_kwh = False
    if detailed_slots:
        for row in detailed_slots:
            if not isinstance(row, dict):
                continue
            dt = _parse_iso_dt(row.get("period_start") or row.get("datetime"), tz)
            if dt is None or dt.date() != today_date:
                continue
            try:
                if "pv_estimate" in row and row.get("pv_estimate") is not None:
                    est_kw = max(0.0, float(row["pv_estimate"]))
                elif "kwh" in row and row.get("kwh") is not None:
                    est_kw = max(0.0, float(row["kwh"]))
                    used_hourly_kwh = True
                elif "watts" in row and row.get("watts") is not None:
                    est_kw = max(0.0, float(row["watts"]) / 1000.0)
                else:
                    continue
            except (TypeError, ValueError):
                continue
            cal_kw = est_kw * factor
            parsed_slots.append({"start": dt, "raw_kw": est_kw, "cal_kw": cal_kw})
        parsed_slots.sort(key=lambda s: s["start"])

    # Determine slot duration (0.25h Helios 15-min, 0.5h Solcast, 1.0h Helios hourly)
    slot_hours = 1.0 if used_hourly_kwh else 0.5
    if len(parsed_slots) >= 2:
        diff_h = (parsed_slots[1]["start"] - parsed_slots[0]["start"]).total_seconds() / 3600.0
        if 0.2 <= diff_h <= 1.1:
            slot_hours = diff_h

    # Remaining forecast & daytime surplus (ONLY summing daylight slots where PV > base load)
    daytime_surplus_remaining_kwh = 0.0
    curve_remaining_kwh = 0.0
    remaining_daylight_end: datetime.datetime | None = None
    cal_curve_points: list[dict[str, Any]] = []

    if parsed_slots:
        for slot in parsed_slots:
            st = slot["start"]
            end = st + datetime.timedelta(hours=slot_hours)
            base_kw = float(bins[st.hour])
            cal_kw = slot["cal_kw"]
            cal_curve_points.append(
                {
                    "period_start": st.isoformat(),
                    "pv_kw": round(cal_kw, 3),
                    "base_kw": round(base_kw, 3),
                    "surplus_kw": round(max(0.0, cal_kw - base_kw), 3),
                }
            )
            if cal_kw > 0.05:
                remaining_daylight_end = end
            if end > now_local:
                frac = (
                    (end - now_local).total_seconds() / (slot_hours * 3600.0)
                    if st < now_local
                    else 1.0
                )
                slot_kwh = cal_kw * slot_hours * frac
                slot_base_kwh = base_kw * slot_hours * frac
                curve_remaining_kwh += slot_kwh
                if cal_kw > 0.05:
                    daytime_surplus_remaining_kwh += max(0.0, slot_kwh - slot_base_kwh)
    else:
        curve_remaining_kwh = max(0.0, (raw_remaining_kwh or 0.0) * factor)

    if raw_remaining_kwh is not None:
        calibrated_remaining_kwh = round(max(0.0, raw_remaining_kwh * factor), 2)
    else:
        calibrated_remaining_kwh = round(max(0.0, curve_remaining_kwh), 2)

    actual_today = max(0.0, float(actual_solar_today_kwh or 0.0))
    if raw_today_kwh is not None:
        calibrated_today_kwh = round(max(actual_today, actual_today + calibrated_remaining_kwh), 2)
    else:
        calibrated_today_kwh = round(actual_today + calibrated_remaining_kwh, 2)

    calibrated_tomorrow_kwh = (
        round(max(0.0, raw_tomorrow_kwh * factor), 2) if raw_tomorrow_kwh is not None else None
    )

    # Dynamic Optimal Appliance Window: best contiguous 2h-4h daylight window maximizing PV - base load
    win_start: datetime.datetime | None = None
    win_end: datetime.datetime | None = None
    peak_kw = 0.0

    if parsed_slots:
        peak_slot = max(parsed_slots, key=lambda s: s["cal_kw"])
        peak_kw = round(peak_slot["cal_kw"], 2)
        if peak_kw >= 0.8:
            # Find all contiguous slots >= 60% of peak (min 1.0 kW)
            threshold = max(0.8, peak_kw * 0.60)
            best_score = -1.0
            best_slice: list[dict[str, Any]] = []
            cur_slice: list[dict[str, Any]] = []
            for slot in parsed_slots:
                if slot["cal_kw"] >= threshold:
                    cur_slice.append(slot)
                else:
                    if cur_slice:
                        score = sum(
                            max(0.0, s["cal_kw"] - float(bins[s["start"].hour])) for s in cur_slice
                        )
                        if score > best_score:
                            best_score = score
                            best_slice = cur_slice
                        cur_slice = []
            if cur_slice:
                score = sum(
                    max(0.0, s["cal_kw"] - float(bins[s["start"].hour])) for s in cur_slice
                )
                if score > best_score:
                    best_slice = cur_slice

            if best_slice:
                win_start = best_slice[0]["start"]
                win_end = best_slice[-1]["start"] + datetime.timedelta(hours=slot_hours)
                # Ensure window is at least 2 hours wide around peak when daylight allows
                if (win_end - win_start).total_seconds() < 7200:
                    win_start = peak_slot["start"] - datetime.timedelta(minutes=60)
                    win_end = peak_slot["start"] + datetime.timedelta(minutes=60)
                # Cap overly broad summer windows to best 4-hour block
                max_len = datetime.timedelta(hours=4)
                if (win_end - win_start) > max_len:
                    slots_needed = max(1, int(round(4.0 / slot_hours)))
                    best_sub_score = -1.0
                    best_sub_start = 0
                    for i in range(0, max(1, len(best_slice) - slots_needed + 1)):
                        sub = best_slice[i : i + slots_needed]
                        sc = sum(
                            max(0.0, s["cal_kw"] - float(bins[s["start"].hour])) for s in sub
                        )
                        if sc > best_sub_score:
                            best_sub_score = sc
                            best_sub_start = i
                    win_start = best_slice[best_sub_start]["start"]
                    win_end = win_start + max_len

    # Fallback to peak_time ± 1h if no curve slots exist
    if win_start is None and peak_time_fallback:
        pdt = _parse_iso_dt(peak_time_fallback, tz)
        if pdt is not None and pdt.date() == today_date:
            win_start = pdt - datetime.timedelta(hours=1)
            win_end = pdt + datetime.timedelta(hours=1)

    window_active = bool(win_start and win_end and win_start <= now_local <= win_end)
    surplus_kwh = round(max(0.0, daytime_surplus_remaining_kwh), 2)

    possible_laundry = int(math.floor(surplus_kwh / laundry_pair_kwh)) if laundry_pair_kwh > 0 else 0
    possible_dryer = int(math.floor(surplus_kwh / dryer_kwh)) if dryer_kwh > 0 else 0
    possible_washer = int(math.floor(surplus_kwh / washer_kwh)) if washer_kwh > 0 else 0
    possible_dishwasher = int(math.floor(surplus_kwh / dishwasher_kwh)) if dishwasher_kwh > 0 else 0
    shift_spread = (
        max(0.0, import_rate - effective_export_rate)
        if effective_export_rate is not None
        else 0.0
    )

    return {
        "provider": forecast_provider,
        "calibration_factor": round(factor, 3),
        "calibrated_today_kwh": calibrated_today_kwh,
        "calibrated_remaining_kwh": calibrated_remaining_kwh,
        "calibrated_tomorrow_kwh": calibrated_tomorrow_kwh,
        "daytime_surplus_remaining_kwh": surplus_kwh,
        "peak_kw": peak_kw,
        "window_start": win_start.isoformat() if win_start else None,
        "window_end": win_end.isoformat() if win_end else None,
        "window_start_dt": win_start,
        "window_end_dt": win_end,
        "window_active": window_active,
        "sunset_dt": remaining_daylight_end,
        "possible_laundry_loads": possible_laundry,
        "possible_dryer_loads": possible_dryer,
        "possible_washer_loads": possible_washer,
        "possible_dishwasher_loads": possible_dishwasher,
        "laundry_pair_kwh": round(laundry_pair_kwh, 2),
        "dryer_cycle_kwh": round(dryer_kwh, 2),
        "washer_cycle_kwh": round(washer_kwh, 2),
        "dishwasher_cycle_kwh": round(dishwasher_kwh, 2),
        "laundry_shift_savings_usd": round(laundry_pair_kwh * shift_spread, 2),
        "dishwasher_shift_savings_usd": round(dishwasher_kwh * shift_spread, 2),
        "laundry_cycle_cost_usd": round(laundry_pair_kwh * import_rate, 2),
        "dishwasher_cycle_cost_usd": round(dishwasher_kwh * import_rate, 2),
        "daily_non_ev_baseline_kwh": round(sum(float(x) for x in bins), 2),
        "calibrated_curve": cal_curve_points,
    }


# Backwards-compatible aliases for legacy imports
update_solcast_calibration = update_forecast_calibration
analyze_solcast_curve = analyze_forecast_curve
