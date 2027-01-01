"""Unit tests for Powerwall 3 efficiency math and persistent storage."""

from __future__ import annotations

import asyncio
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests.ha_mock import setup_ha_mocks

setup_ha_mocks()

from custom_components.passable_energy.efficiency import (
    compute_effective_ac_efficiency,
    update_powerwall_efficiency_ledger,
)
from custom_components.passable_energy.storage import EnergyStorage, get_default_ledger


class TestEfficiencyAndStorage(unittest.TestCase):
    def test_effective_ac_efficiency_below_dc_pack(self) -> None:
        ac = compute_effective_ac_efficiency(95.7, idle_tare_w=32.0, typical_daily_cycled_kwh=10.0)
        self.assertGreaterEqual(ac, 86.0)
        self.assertLessEqual(ac, 91.5)

    def test_dc_efficiency_requires_tight_soc_and_50kwh(self) -> None:
        eff = get_default_ledger()["efficiency"]
        eff["dc_baseline_charged_kwh"] = 1000.0
        eff["dc_baseline_discharged_kwh"] = 950.0

        # Outside 49-51% SoC band (e.g. 54%) must be ignored
        self.assertFalse(update_powerwall_efficiency_ledger(eff, 54.0, 1060.0, 1007.0))
        # Insufficient throughput (20 kWh < 50 kWh) must be ignored
        self.assertFalse(update_powerwall_efficiency_ledger(eff, 50.0, 1020.0, 969.0))
        # Valid update at 50.0% SoC over 60 kWh throughput (57/60 = 95.0%)
        self.assertTrue(update_powerwall_efficiency_ledger(eff, 50.0, 1060.0, 1007.0))
        self.assertEqual(eff["samples"], 1)
        self.assertAlmostEqual(eff["dc_pack_efficiency_pct"], 0.35 * 95.0 + 0.65 * 95.7, places=1)

    def test_storage_persistence_survives_reload(self) -> None:
        async def _run() -> None:
            hass = mock.MagicMock()
            store1 = EnergyStorage(hass)
            await store1.async_load()
            store1.data["appliances"]["dryer"]["avg_kwh"] = 2.41
            store1.data["billing_cycle"]["imported_kwh"] = 321.5
            store1.mark_dirty()
            await store1.async_save(force=True)

            # Simulate restart loading into the same Store backing
            store2 = EnergyStorage(hass)
            store2._store = store1._store
            await store2.async_load()
            self.assertAlmostEqual(store2.data["appliances"]["dryer"]["avg_kwh"], 2.41, places=2)
            self.assertAlmostEqual(store2.data["billing_cycle"]["imported_kwh"], 321.5, places=1)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
