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
    format_lg_instructions_payload,
    should_auto_start_appliance,
    update_appliance_cycle_ledger,
)
from custom_components.passable_energy.forecast import (
    analyze_solcast_curve,
    update_solcast_calibration,
)
from custom_components.passable_energy.storage import get_default_ledger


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


if __name__ == "__main__":
    unittest.main()
