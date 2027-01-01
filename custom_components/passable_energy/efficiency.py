"""Powerwall 3 DC Pack & Effective AC Round-Trip Efficiency calculations."""

from __future__ import annotations

import datetime
from typing import Any

from .const import (
    DEFAULT_DC_MIN_THROUGHPUT_KWH,
    DEFAULT_DC_SOC_BAND_HIGH,
    DEFAULT_DC_SOC_BAND_LOW,
    DEFAULT_IDLE_TARE_W,
    DEFAULT_INVERTER_BASE_LOAD_EFF,
    DEFAULT_INVERTER_EXPORT_EFF,
)


def compute_effective_ac_efficiency(
    dc_pack_efficiency_pct: float,
    idle_tare_w: float = DEFAULT_IDLE_TARE_W,
    typical_daily_cycled_kwh: float = 10.0,
    inverter_base_load_eff: float = DEFAULT_INVERTER_BASE_LOAD_EFF,
    inverter_export_eff: float = DEFAULT_INVERTER_EXPORT_EFF,
) -> float:
    """Compute effective AC round-trip retention vs. direct midday solar export.

    Powerwall 3 is DC-coupled. Tesla's battery_charged/discharged counters reflect
    DC bus <-> LFP cell energy (~95-97%). Storing solar to power overnight base
    loads (300-700 W) pays the low-load DC->AC inverter penalty plus idle standby
    tare compared to exporting solar at peak midday inverter efficiency.
    """
    dc_ratio = max(0.75, min(0.995, dc_pack_efficiency_pct / 100.0))
    inv_penalty = inverter_base_load_eff / max(0.85, inverter_export_eff)
    daily_tare_kwh = (max(0.0, idle_tare_w) * 24.0) / 1000.0
    cycled = max(4.0, typical_daily_cycled_kwh)
    # Only attribute ~1/3 of continuous standby tare as incremental active cycling loss
    tare_retention = max(0.90, 1.0 - (daily_tare_kwh * 0.35) / cycled)
    eff_pct = dc_ratio * inv_penalty * tare_retention * 100.0
    return round(max(75.0, min(95.0, eff_pct)), 1)


def update_powerwall_efficiency_ledger(
    eff_ledger: dict[str, Any],
    soc_pct: float | None,
    lifetime_charged_kwh: float | None,
    lifetime_discharged_kwh: float | None,
    now_iso: str | None = None,
) -> bool:
    """Update DC pack & effective AC efficiency using tight matched-SoC windows.

    Returns True if ledger state changed.
    """
    if (
        soc_pct is None
        or lifetime_charged_kwh is None
        or lifetime_discharged_kwh is None
    ):
        return False

    if not (DEFAULT_DC_SOC_BAND_LOW <= soc_pct <= DEFAULT_DC_SOC_BAND_HIGH):
        return False

    base_chg = eff_ledger.get("dc_baseline_charged_kwh")
    base_dis = eff_ledger.get("dc_baseline_discharged_kwh")

    if base_chg is None or base_dis is None or lifetime_charged_kwh < float(base_chg):
        eff_ledger["dc_baseline_charged_kwh"] = round(lifetime_charged_kwh, 3)
        eff_ledger["dc_baseline_discharged_kwh"] = round(lifetime_discharged_kwh, 3)
        return True

    delta_chg = lifetime_charged_kwh - float(base_chg)
    delta_dis = lifetime_discharged_kwh - float(base_dis)

    if delta_chg < DEFAULT_DC_MIN_THROUGHPUT_KWH or delta_dis <= 0:
        return False

    raw_dc_pct = max(75.0, min(99.5, (delta_dis / delta_chg) * 100.0))
    prev_dc_pct = float(eff_ledger.get("dc_pack_efficiency_pct", 95.7))
    alpha = 0.35
    new_dc_pct = round(alpha * raw_dc_pct + (1.0 - alpha) * prev_dc_pct, 1)

    eff_ledger["dc_pack_efficiency_pct"] = new_dc_pct
    eff_ledger["dc_baseline_charged_kwh"] = round(lifetime_charged_kwh, 3)
    eff_ledger["dc_baseline_discharged_kwh"] = round(lifetime_discharged_kwh, 3)
    eff_ledger["samples"] = int(eff_ledger.get("samples", 0)) + 1
    eff_ledger["last_updated"] = now_iso or datetime.datetime.now(datetime.timezone.utc).isoformat()

    tare_w = float(eff_ledger.get("idle_tare_w", DEFAULT_IDLE_TARE_W))
    eff_ledger["ac_effective_efficiency_pct"] = compute_effective_ac_efficiency(
        new_dc_pct, idle_tare_w=tare_w
    )
    return True
