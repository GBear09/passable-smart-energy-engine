"""Unit tests for Solcast curve calibration, optimal window, and appliance auto-start gating."""

from __future__ import annotations

import datetime
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests.ha_mock import setup_ha_mocks

setup_ha_mocks()

from custom_components.passable_energy.appliances import (
    format_daily_advisor_payload,
    format_lg_instructions_payload,
    should_auto_start_appliance,
    update_appliance_cycle_ledger,
)
from custom_components.passable_energy.const import DEFAULT_HOURLY_LOAD_KWH
from custom_components.passable_energy.coordinator import (
    update_daily_usage_and_hourly_base,
)
from custom_components.passable_energy.forecast import (
    analyze_forecast_curve,
    analyze_solcast_curve,
    update_forecast_calibration,
    update_solcast_calibration,
)
from custom_components.passable_energy.storage import EnergyStorage, get_default_ledger


class TestForecastAndAppliances(unittest.TestCase):
    def setUp(self) -> None:
        self.tz = datetime.timezone(datetime.timedelta(hours=-5))
        self.ledger = get_default_ledger(datetime.datetime(2027, 1, 1, 9, 30, tzinfo=self.tz))

    def test_solcast_curve_window_and_calibration(self) -> None:
        slots = [
            {"period_start": f"2027-01-01T{h:02d}:00:00-05:00", "pv_estimate": kw}
            for h, kw in (
                (8, 0.4), (9, 1.2), (10, 1.9), (11, 2.1),
                (12, 2.8), (13, 3.1), (14, 2.7), (15, 1.0), (16, 0.1),
            )
        ]
        now = datetime.datetime(2027, 1, 1, 9, 30, tzinfo=self.tz)
        res = analyze_solcast_curve(
            now_local=now,
            detailed_slots=slots,
            raw_today_kwh=15.3,
            raw_remaining_kwh=14.0,
            raw_tomorrow_kwh=12.0,
            actual_solar_today_kwh=1.0,
            peak_time_fallback=None,
            hourly_load_kwh=self.ledger["hourly_load_kwh"],
            calibration_ratio=0.85,
            calibrate_enabled=True,
            appliance_avg_kwh={"dryer": 2.2, "washer": 0.2, "dishwasher": 0.94},
            import_rate=0.41166,
        )
        self.assertIsNotNone(res["window_start_dt"])
        self.assertFalse(res["window_active"])  # 9:30 AM is BEFORE the midday window
        self.assertGreaterEqual(res["window_start_dt"].hour, 11)
        self.assertGreater(res["daytime_surplus_remaining_kwh"], 2.4)
        self.assertGreaterEqual(res["possible_laundry_loads"], 1)

    def test_prevents_933am_early_start_and_ev_conflict(self) -> None:
        now = datetime.datetime(2027, 1, 1, 9, 33, tzinfo=self.tz)
        win_start = datetime.datetime(2027, 1, 1, 12, 0, tzinfo=self.tz)
        win_end = datetime.datetime(2027, 1, 1, 14, 30, tzinfo=self.tz)
        sunset = datetime.datetime(2027, 1, 1, 16, 30, tzinfo=self.tz)

        # Must NOT fire at 9:33 AM even when surplus > cycle_kwh!
        ok, reason = should_auto_start_appliance(
            enabled=True,
            grid_online=True,
            remote_start_on=True,
            is_active=False,
            ev_charging=False,
            now_local=now,
            window_start_dt=win_start,
            window_end_dt=win_end,
            sunset_dt=sunset,
            window_active=False,
            live_pv_kw=1.5,
            home_load_kw=0.7,
            daytime_surplus_remaining_kwh=5.4,
            cycle_avg_kwh=0.2,
            cycle_avg_min=45.0,
        )
        self.assertFalse(ok)
        self.assertEqual(reason, "waiting_for_optimal_window")

        # Must NOT fire during EV9 charging even inside optimal window
        ok_ev, reason_ev = should_auto_start_appliance(
            enabled=True,
            grid_online=True,
            remote_start_on=True,
            is_active=False,
            ev_charging=True,
            now_local=datetime.datetime(2027, 1, 1, 12, 30, tzinfo=self.tz),
            window_start_dt=win_start,
            window_end_dt=win_end,
            sunset_dt=sunset,
            window_active=True,
            live_pv_kw=2.8,
            home_load_kw=0.8,
            daytime_surplus_remaining_kwh=4.0,
            cycle_avg_kwh=2.2,
            cycle_avg_min=55.0,
        )
        self.assertFalse(ok_ev)
        self.assertEqual(reason_ev, "ev_charging_active")

        # Fires cleanly inside window when EV is idle
        ok_go, reason_go = should_auto_start_appliance(
            enabled=True,
            grid_online=True,
            remote_start_on=True,
            is_active=False,
            ev_charging=False,
            now_local=datetime.datetime(2027, 1, 1, 12, 30, tzinfo=self.tz),
            window_start_dt=win_start,
            window_end_dt=win_end,
            sunset_dt=sunset,
            window_active=True,
            live_pv_kw=2.8,
            home_load_kw=0.8,
            daytime_surplus_remaining_kwh=4.0,
            cycle_avg_kwh=2.2,
            cycle_avg_min=55.0,
        )
        self.assertTrue(ok_go)
        self.assertEqual(reason_go, "inside_optimal_window")

    def test_cycle_ema_tracking_and_dial_first_instructions(self) -> None:
        apps = self.ledger["appliances"]
        # Start dishwasher cycle at 205000 Wh
        self.assertTrue(update_appliance_cycle_ledger(apps, "dishwasher", True, 205000.0, 1000.0))
        # End 120 minutes later at 206100 Wh (1.1 kWh)
        self.assertTrue(update_appliance_cycle_ledger(apps, "dishwasher", False, 206100.0, 8200.0))
        self.assertEqual(apps["dishwasher"]["cycles"], 1)
        self.assertAlmostEqual(apps["dishwasher"]["avg_kwh"], 0.2 * 1.1 + 0.8 * 0.94, places=3)

        instr = format_lg_instructions_payload()
        self.assertIn("Turn the cycle dial", instr["message"])
        self.assertIn("Remote Start", instr["message"])

    def test_solcast_calibration_updates_once_per_day(self) -> None:
        cal = self.ledger["solcast_calibration"]
        morning = datetime.datetime(2027, 1, 1, 7, 0, tzinfo=self.tz)
        night = datetime.datetime(2027, 1, 1, 21, 30, tzinfo=self.tz)
        self.assertTrue(update_solcast_calibration(cal, morning, 15.0, 0.0))
        self.assertTrue(update_solcast_calibration(cal, night, 15.0, 12.0))
        self.assertEqual(cal["samples"], 1)
        # Observed ratio 12/15 = 0.80 blended with 0.85 -> 0.842
        self.assertAlmostEqual(cal["ratio"], 0.842, places=3)
        # Calling again same night must not double-count
        self.assertFalse(update_solcast_calibration(cal, night, 15.0, 12.0))

    def test_hourly_base_excludes_ev_and_discretionary_appliances(self) -> None:
        t1 = datetime.datetime(2027, 1, 1, 12, 5, tzinfo=self.tz)
        t2 = datetime.datetime(2027, 1, 1, 13, 5, tzinfo=self.tz)
        prev_bin = float(self.ledger["hourly_load_kwh"][12])

        _, dirty1 = update_daily_usage_and_hourly_base(
            self.ledger,
            t1,
            home_today=5.0,
            ev_wh=100000.0,
            dryer_wh=50000.0,
            washer_wh=10000.0,
            dishwasher_wh=20000.0,
        )
        self.assertTrue(dirty1)

        # +11.7 kWh home delta = 7.0 EV + 3.0 dryer + 0.0 washer + 1.0 DW + 0.7 base
        summary, dirty2 = update_daily_usage_and_hourly_base(
            self.ledger,
            t2,
            home_today=16.7,
            ev_wh=107000.0,
            dryer_wh=53000.0,
            washer_wh=10000.0,
            dishwasher_wh=21000.0,
        )
        self.assertTrue(dirty2)
        expected_bin = round(0.08 * 0.7 + 0.92 * prev_bin, 3)
        self.assertAlmostEqual(self.ledger["hourly_load_kwh"][12], expected_bin, places=3)
        self.assertAlmostEqual(summary["today_discretionary_kwh"], 4.0, places=2)
        self.assertTrue(summary["is_laundry_day_today"])

    def test_daily_usage_classifies_laundry_vs_non_laundry_days(self) -> None:
        d1 = datetime.datetime(2027, 1, 1, 8, 0, tzinfo=self.tz)
        d1_late = datetime.datetime(2027, 1, 1, 23, 50, tzinfo=self.tz)
        d2 = datetime.datetime(2027, 1, 2, 0, 5, tzinfo=self.tz)
        d2_late = datetime.datetime(2027, 1, 2, 23, 50, tzinfo=self.tz)
        d3 = datetime.datetime(2027, 1, 3, 0, 5, tzinfo=self.tz)

        start_typical = float(self.ledger["daily_usage"]["typical_non_ev_kwh"])
        start_laundry = float(self.ledger["daily_usage"]["laundry_day_kwh"])
        start_non_laundry = float(self.ledger["daily_usage"]["non_laundry_day_kwh"])

        # Day 1: Laundry day (dryer +2.8 kWh, EV +10 kWh, total home 31.0 -> non-EV 21.0)
        update_daily_usage_and_hourly_base(
            self.ledger, d1, home_today=5.0, ev_wh=0.0, dryer_wh=0.0, washer_wh=0.0, dishwasher_wh=0.0
        )
        update_daily_usage_and_hourly_base(
            self.ledger, d1_late, home_today=31.0, ev_wh=10000.0, dryer_wh=2800.0, washer_wh=200.0, dishwasher_wh=0.0
        )
        # Rollover to Day 2 -> finalizes Day 1 as laundry day
        update_daily_usage_and_hourly_base(
            self.ledger, d2, home_today=0.2, ev_wh=10000.0, dryer_wh=2800.0, washer_wh=200.0, dishwasher_wh=0.0
        )
        du = self.ledger["daily_usage"]
        self.assertEqual(du["samples_total"], 1)
        self.assertEqual(du["samples_laundry"], 1)
        self.assertEqual(du["samples_non_laundry"], 0)
        self.assertEqual(du["last_day_type"], "laundry")
        self.assertAlmostEqual(du["typical_non_ev_kwh"], round(0.12 * 21.0 + 0.88 * start_typical, 2), places=2)
        self.assertAlmostEqual(du["laundry_day_kwh"], round(0.15 * 21.0 + 0.85 * start_laundry, 2), places=2)
        self.assertAlmostEqual(du["non_laundry_day_kwh"], start_non_laundry, places=2)

        # Day 2: Non-laundry day (no dryer/washer, total home 14.0 -> non-EV 14.0)
        update_daily_usage_and_hourly_base(
            self.ledger, d2_late, home_today=14.0, ev_wh=10000.0, dryer_wh=2800.0, washer_wh=200.0, dishwasher_wh=0.0
        )
        # Rollover to Day 3 -> finalizes Day 2 as non-laundry day
        update_daily_usage_and_hourly_base(
            self.ledger, d3, home_today=0.1, ev_wh=10000.0, dryer_wh=2800.0, washer_wh=200.0, dishwasher_wh=0.0
        )
        self.assertEqual(du["samples_total"], 2)
        self.assertEqual(du["samples_laundry"], 1)
        self.assertEqual(du["samples_non_laundry"], 1)
        self.assertEqual(du["last_day_type"], "non_laundry")
        self.assertAlmostEqual(du["non_laundry_day_kwh"], round(0.15 * 14.0 + 0.85 * start_non_laundry, 2), places=2)

    def test_base_profile_v2_migration_runs_once(self) -> None:
        import asyncio

        async def _run() -> None:
            store = EnergyStorage(None)
            legacy_bins = [0.88] * 24
            store._store._data = {"hourly_load_kwh": legacy_bins}
            await store.async_load()
            self.assertEqual(store.data["hourly_load_kwh"], list(DEFAULT_HOURLY_LOAD_KWH))
            self.assertTrue(store.data["daily_usage"]["base_profile_migrated_v2"])

            # Subsequent learned edit persists across reload
            store.data["hourly_load_kwh"][10] = 0.51
            await store.async_save(force=True)
            await store.async_load()
            self.assertAlmostEqual(store.data["hourly_load_kwh"][10], 0.51, places=3)

        asyncio.run(_run())

    def test_daily_advisor_notification_shows_kwh_and_only_schedule_z_savings(self) -> None:
        slots = [
            {"period_start": f"2027-01-02T{h:02d}:00:00-05:00", "pv_estimate": kw}
            for h, kw in ((10, 2.0), (11, 2.8), (12, 3.2), (13, 3.0), (14, 2.5))
        ]
        now = datetime.datetime(2027, 1, 2, 7, 0, tzinfo=self.tz)
        apps = {"dryer": 2.5, "washer": 0.25, "dishwasher": 0.94}

        fc_net_import = analyze_solcast_curve(
            now_local=now,
            detailed_slots=slots,
            raw_today_kwh=13.5,
            raw_remaining_kwh=13.5,
            raw_tomorrow_kwh=10.0,
            actual_solar_today_kwh=0.0,
            peak_time_fallback=None,
            hourly_load_kwh=self.ledger["hourly_load_kwh"],
            calibration_ratio=0.85,
            calibrate_enabled=True,
            appliance_avg_kwh=apps,
            import_rate=0.41166,
            effective_export_rate=0.41166,
        )
        msg_ni = format_daily_advisor_payload(
            forecast_data=fc_net_import,
            ev_charging=False,
            washer_remote_ready=False,
            washer_active=False,
            dryer_remote_ready=False,
            dryer_active=False,
            powerwall_strategy="Backup (1:1 Net Import)",
        )["message"]
        self.assertIn("~2.8 kWh/pair", msg_ni)
        self.assertIn("~0.9 kWh/load", msg_ni)
        self.assertNotIn("$", msg_ni)

        fc_net_export = analyze_solcast_curve(
            now_local=now,
            detailed_slots=slots,
            raw_today_kwh=13.5,
            raw_remaining_kwh=13.5,
            raw_tomorrow_kwh=10.0,
            actual_solar_today_kwh=0.0,
            peak_time_fallback=None,
            hourly_load_kwh=self.ledger["hourly_load_kwh"],
            calibration_ratio=0.85,
            calibrate_enabled=True,
            appliance_avg_kwh=apps,
            import_rate=0.41166,
            effective_export_rate=0.35120,
        )
        msg_ne = format_daily_advisor_payload(
            forecast_data=fc_net_export,
            ev_charging=False,
            washer_remote_ready=False,
            washer_active=False,
            dryer_remote_ready=False,
            dryer_active=False,
            powerwall_strategy="Self-Consumption (Schedule Z)",
        )["message"]
        self.assertIn("~2.8 kWh/pair, saves ~$0.17/pair", msg_ne)
        self.assertIn("saves ~$0.06/load", msg_ne)

    def test_helios_hourly_and_15min_curves_and_unity_calibration(self) -> None:
        now = datetime.datetime(2027, 1, 2, 7, 30, tzinfo=self.tz)
        helios_hours = [
            {"datetime": f"2027-01-02T{h:02d}:00:00-05:00", "hour": h, "kwh": kwh}
            for h, kwh in ((9, 0.7), (10, 1.4), (11, 1.8), (12, 2.2), (13, 2.4), (14, 1.9), (15, 0.8))
        ]
        res_h = analyze_solcast_curve(
            now_local=now,
            detailed_slots=helios_hours,
            raw_today_kwh=11.2,
            raw_remaining_kwh=11.2,
            raw_tomorrow_kwh=14.3,
            actual_solar_today_kwh=0.0,
            peak_time_fallback=None,
            hourly_load_kwh=self.ledger["hourly_load_kwh"],
            calibration_ratio=1.0,
            calibrate_enabled=True,
            appliance_avg_kwh={"dryer": 2.5, "washer": 0.25, "dishwasher": 0.94},
            import_rate=0.41166,
            effective_export_rate=0.41166,
            forecast_provider="helios",
        )
        self.assertEqual(res_h["provider"], "helios")
        self.assertAlmostEqual(res_h["calibration_factor"], 1.0, places=3)
        self.assertAlmostEqual(res_h["calibrated_today_kwh"], 11.2, places=2)
        self.assertIsNotNone(res_h["window_start_dt"])
        self.assertGreater(res_h["daytime_surplus_remaining_kwh"], 5.0)
        self.assertGreaterEqual(res_h["possible_laundry_loads"], 2)

        helios_15m = [
            {"datetime": f"2027-01-02T12:{m:02d}:00-05:00", "watts": 2400.0}
            for m in (0, 15, 30, 45)
        ] + [
            {"datetime": f"2027-01-02T13:{m:02d}:00-05:00", "watts": 2400.0}
            for m in (0, 15, 30, 45)
        ]
        res_15 = analyze_solcast_curve(
            now_local=now,
            detailed_slots=helios_15m,
            raw_today_kwh=None,
            raw_remaining_kwh=None,
            raw_tomorrow_kwh=14.3,
            actual_solar_today_kwh=0.0,
            peak_time_fallback=None,
            hourly_load_kwh=self.ledger["hourly_load_kwh"],
            calibration_ratio=1.0,
            calibrate_enabled=True,
            forecast_provider="helios",
        )
        self.assertAlmostEqual(res_15["calibrated_remaining_kwh"], 4.8, places=2)
        self.assertEqual(res_15["peak_kw"], 2.4)

    def test_helios_calibration_defaults_to_1_0_independent_of_solcast(self) -> None:
        self.assertAlmostEqual(self.ledger["helios_calibration"]["ratio"], 1.0, places=3)
        self.assertAlmostEqual(self.ledger["solcast_calibration"]["ratio"], 0.85, places=3)
        self.assertEqual(self.ledger["settings"]["forecast_provider"], "helios")

    def test_calibrate_solar_forecast_migration_and_generic_names(self) -> None:
        import asyncio

        async def _run() -> None:
            store = EnergyStorage(None)
            store._store._data = {
                "settings": {"calibrate_solcast_forecast": True},
                "daily_usage": {"base_profile_migrated_v2": True},
            }
            await store.async_load()
            self.assertTrue(store.data["settings"]["calibrate_solar_forecast"])
            self.assertNotIn("calibrate_solcast_forecast", store.data["settings"])

            # Fresh defaults disable extra calibration for self-learning Helios
            fresh = get_default_ledger()
            self.assertFalse(fresh["settings"]["calibrate_solar_forecast"])

        asyncio.run(_run())
        self.assertIs(update_forecast_calibration, update_solcast_calibration)
        self.assertIs(analyze_forecast_curve, analyze_solcast_curve)


if __name__ == "__main__":
    unittest.main()
