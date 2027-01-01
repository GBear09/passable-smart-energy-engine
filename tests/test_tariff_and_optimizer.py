"""Unit tests for tariff calculations, parsers, and Powerwall strategy optimizer."""

from __future__ import annotations

import datetime
import io
import os
import sys
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests.ha_mock import setup_ha_mocks

setup_ha_mocks()

from custom_components.passable_energy.coordinator import evaluate_powerwall_strategy
from custom_components.passable_energy.storage import get_default_ledger
from custom_components.passable_energy.tariff import (
    compute_tariff_metrics,
    get_ev_offpeak_credit_rate,
    is_ev_offpeak_hour,
    parse_amesbury_supply_rate_html,
    parse_massgov_basic_service_xlsx,
)


class TestTariffAndOptimizer(unittest.TestCase):
    def setUp(self) -> None:
        self.tz = datetime.timezone(datetime.timedelta(hours=-5))
        self.now = datetime.datetime(2027, 1, 1, 10, 0, tzinfo=self.tz)
        self.ledger = get_default_ledger(self.now)

    def test_net_import_regime_uses_full_retail_and_favors_backup(self) -> None:
        bc = self.ledger["billing_cycle"]
        bc["imported_kwh"] = 180.0
        bc["exported_kwh"] = 40.0
        metrics = compute_tariff_metrics(self.ledger["tariffs"], bc, self.now)

        self.assertAlmostEqual(metrics["import_rate"], 0.41166, places=5)
        self.assertAlmostEqual(metrics["schedule_z_rate"], 0.35120, places=5)
        self.assertTrue(metrics["is_net_import_billing"])
        self.assertEqual(metrics["effective_export_rate"], 0.41166)

        strat = evaluate_powerwall_strategy(
            grid_online=True,
            storm_watch_active=False,
            vpp_active=False,
            ev_pause_active=False,
            auto_optimize_enabled=True,
            current_mode="self_consumption",
            import_rate=metrics["import_rate"],
            effective_export_rate=metrics["effective_export_rate"],
            ac_efficiency_pct=89.0,
            billing_regime=metrics["billing_regime"],
            last_mode_change_ts=0.0,
            now_ts=10000.0,
        )
        self.assertEqual(strat["target_mode"], "backup")
        self.assertTrue(strat["should_switch"])
        self.assertIn("1:1 Net Import", strat["label"])

    def test_net_export_regime_uses_schedule_z_and_favors_self_consumption(self) -> None:
        june = datetime.datetime(2027, 6, 15, 11, 0, tzinfo=self.tz)
        bc = {
            "period_start": "2027-05-28",
            "period_end": "2027-06-28",
            "imported_kwh": 120.0,
            "exported_kwh": 260.0,
        }
        metrics = compute_tariff_metrics(self.ledger["tariffs"], bc, june)
        self.assertFalse(metrics["is_net_import_billing"])
        self.assertAlmostEqual(metrics["effective_export_rate"], 0.35120, places=5)

        strat = evaluate_powerwall_strategy(
            grid_online=True,
            storm_watch_active=False,
            vpp_active=False,
            ev_pause_active=False,
            auto_optimize_enabled=True,
            current_mode="backup",
            import_rate=metrics["import_rate"],
            effective_export_rate=metrics["effective_export_rate"],
            ac_efficiency_pct=89.0,
            billing_regime=metrics["billing_regime"],
            last_mode_change_ts=0.0,
            now_ts=10000.0,
        )
        # 0.41166 * 0.89 = 0.36638 > 0.35120 + 0.006
        self.assertEqual(strat["target_mode"], "self_consumption")
        self.assertTrue(strat["should_switch"])

    def test_hysteresis_and_dwell_prevent_chatter(self) -> None:
        strat = evaluate_powerwall_strategy(
            grid_online=True,
            storm_watch_active=False,
            vpp_active=False,
            ev_pause_active=False,
            auto_optimize_enabled=True,
            current_mode="self_consumption",
            import_rate=0.41166,
            effective_export_rate=0.41166,
            ac_efficiency_pct=89.0,
            billing_regime="1:1 Net Import",
            last_mode_change_ts=9500.0,
            now_ts=10000.0,  # Only 500s < 1800s dwell
        )
        self.assertFalse(strat["should_switch"])

        deadband = evaluate_powerwall_strategy(
            grid_online=True,
            storm_watch_active=False,
            vpp_active=False,
            ev_pause_active=False,
            auto_optimize_enabled=True,
            current_mode="backup",
            import_rate=0.40000,
            effective_export_rate=0.35800,  # Within +-0.006 of 0.356
            ac_efficiency_pct=89.0,
            billing_regime="Schedule Z Net Export",
            last_mode_change_ts=0.0,
            now_ts=10000.0,
        )
        self.assertFalse(deadband["should_switch"])
        self.assertIn("Deadband", deadband["label"])

    def test_vpp_storm_outage_ev_locks(self) -> None:
        for flag, expected_label in (
            ({"grid_online": False}, "Off-Grid Backup"),
            ({"storm_watch_active": True}, "Storm Watch Active"),
            ({"vpp_active": True}, "VPP Event Active"),
        ):
            kw = {
                "grid_online": True,
                "storm_watch_active": False,
                "vpp_active": False,
                "ev_pause_active": False,
                "auto_optimize_enabled": True,
                "current_mode": "self_consumption",
                "import_rate": 0.41166,
                "effective_export_rate": 0.41166,
                "ac_efficiency_pct": 89.0,
                "billing_regime": "1:1 Net Import",
                "last_mode_change_ts": 0.0,
                "now_ts": 10000.0,
            }
            kw.update(flag)
            strat = evaluate_powerwall_strategy(**kw)
            self.assertEqual(strat["label"], expected_label)
            self.assertFalse(strat["should_switch"])

        ev_strat = evaluate_powerwall_strategy(
            grid_online=True,
            storm_watch_active=False,
            vpp_active=False,
            ev_pause_active=True,
            auto_optimize_enabled=True,
            current_mode="self_consumption",
            import_rate=0.41166,
            effective_export_rate=0.35120,
            ac_efficiency_pct=89.0,
            billing_regime="Schedule Z Net Export",
            last_mode_change_ts=0.0,
            now_ts=10000.0,
        )
        self.assertEqual(ev_strat["target_mode"], "backup")
        self.assertTrue(ev_strat["should_switch"])
        self.assertTrue(ev_strat["disable_grid_charge"])

    def test_ev_offpeak_schedule(self) -> None:
        self.assertTrue(is_ev_offpeak_hour(datetime.datetime(2027, 1, 1, 9, 0)))
        self.assertTrue(is_ev_offpeak_hour(datetime.datetime(2027, 1, 1, 22, 0)))
        self.assertFalse(is_ev_offpeak_hour(datetime.datetime(2027, 1, 1, 14, 0)))
        self.assertEqual(get_ev_offpeak_credit_rate(datetime.datetime(2027, 1, 1)), 0.03)
        self.assertEqual(get_ev_offpeak_credit_rate(datetime.datetime(2027, 7, 1)), 0.05)

    def test_amesbury_html_parser_and_malformed_rejection(self) -> None:
        sample = """
        <div>
          <h3>Amesbury Community Choice Power Supply Program</h3>
          <p>Standard (default) — First Point Power — $0.16761/kWh (Oct 2026 - Oct 2028)</p>
        </div>
        """
        self.assertAlmostEqual(parse_amesbury_supply_rate_html(sample), 0.16761, places=5)
        self.assertIsNone(parse_amesbury_supply_rate_html("<p>Rate: $9.99999/kWh</p>"))
        self.assertIsNone(parse_amesbury_supply_rate_html("<html>no rates</html>"))

    def test_massgov_xlsx_parser(self) -> None:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(
                "xl/sharedStrings.xml",
                '<?xml version="1.0"?><sst><si><t>National Grid (MECo)</t></si><si><t>Fixed Residential</t></si></sst>',
            )
            zf.writestr(
                "xl/worksheets/sheet1.xml",
                '<?xml version="1.0"?><worksheet><sheetData>'
                '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1"><v>0.17185</v></c></row>'
                '</sheetData></worksheet>',
            )
        self.assertAlmostEqual(parse_massgov_basic_service_xlsx(buf.getvalue()), 0.17185, places=5)
        self.assertIsNone(parse_massgov_basic_service_xlsx(b"not-a-zip"))


if __name__ == "__main__":
    unittest.main()
