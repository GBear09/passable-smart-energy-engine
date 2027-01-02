# Changelog

## v1.3.0 - 2027-01-02
- **Provider-Generic Forecast Naming:**
  - Renamed `Calibrate Solcast Forecast` switch to **`Calibrate Solar Forecast`** (`switch.passable_smart_energy_engine_calibrate_solar_forecast`), defaulting to `Off` for self-learning Helios while migrating the previous toggle state cleanly from `.storage`.
  - Generalized internal forecast helpers (`update_forecast_calibration`, `analyze_forecast_curve`, keeping backwards-compatible aliases) and added missing Helios + Forecast Provider labels in `strings.json` / `translations/en.json`.
- **Bundled `passable-solar-flow-card` v2.3.0 (EnerLens-Inspired Upgrades):**
  - Added one-tap **Energy Timeframe Mode** (`Live` | `Today` | `7d` | `30d`) switching the hub flow diagram between live `kW` and cumulative `kWh` totals (using daily sensors for `Today` and on-demand recorder statistics for `7d`/`30d`).
  - Added one-tap **Moving-Average Smoothing** (`Raw` → `~2m avg` → `~15m avg`) via a lightweight in-memory ring buffer in `Live` mode.
  - Added **auto-sorted SPAN Load Groups** (descending by live power with `Base` pinned as the remainder) and **branch sub-indicators** (`progress_entity` plus zero-config EV9 battery SoC `%` bar & Washer/Dryer remaining time on active branches).

## v1.2.0 - 2027-01-02
- **Native Helios Forecast Support (Default Primary Provider):**
  - Switched default forecast provider to **Helios** (`sensor.helios_forecast_*`), which beat Solcast on 9 of 10 recent winter days (`0.89 kWh` vs `2.79 kWh` MAE raw / `1.95 kWh` calibrated).
  - Retained **Solcast** as an automatic fallback and selectable option in **Configure** (Options Flow).
  - Added independent `helios_calibration` ledger seeded at `1.00` (never inherits Solcast's `0.85` ratio).
  - Added `forecast_provider` attribute on `sensor.passable_smart_energy_engine_calibrated_solar_forecast_today`.
- **Bundled `passable-solar-flow-card` v2.2.0:**
  - Updated default forecast entities to Helios and added native hourly curve extraction from Helios `attributes.hours` (and Solcast `detailedForecast`/`detailedHourly`) inside the Solar Forecast modal.
  - Added forecast provider tooltip on the `Calibrated Today` row in the Smart Energy Engine modal box.

## v1.1.1 - 2027-01-02
- Daily Solar Surplus notification now displays cycle energy use (`~2.8 kWh/pair`, `~0.9 kWh/load`) instead of misleading full retail cost (`~$1.13/pair`), and only appends dollar savings (`saves ~$0.17/pair`, `saves ~$0.06/load`) during Net-Export (Schedule Z) months when shifting actually reduces the electric bill.

## v1.1.0 - 2027-01-01
- **Base Load vs. Typical & Laundry Day Tracking:**
  - Updated `hourly_load_kwh` base load learning to subtract **EV9, Dryer, Washer, and Dishwasher** deltas (keeping daily cooking & seasonal HVAC inside the base) so laundry/dishwasher runs no longer inflate base load or under-estimate Daytime Solar Surplus.
  - Replaced legacy `21.1 kWh/day` winter seed with the measured ~`15.7 kWh/day` 24-hour winter base shape (one-time `base_profile_migrated_v2` storage migration).
  - Added rolling **Typical Non-EV Day**, **Laundry Day**, and **Non-Laundry Day** daily EMAs and exposed them on `sensor.passable_smart_energy_engine_typical_daily_home_energy` plus attributes on `sensor.passable_smart_energy_engine_daily_non_ev_baseline_energy`.
- **Bundled `passable-solar-flow-card` v2.1.0:**
  - Main Home node now displays compact `Today / Base` (e.g. `12.4/15.7 kWh`) when the engine is loaded.
  - Solar Forecast modal `Smart Energy Engine` box now includes **Daily Home Base** and **Typical / Laundry Day** rows.

## v1.0.4 - 2027-01-01
- Decorated `_on_state_change` in `coordinator.py` with `@callback` so `async_track_state_change_event` executes it on the event loop instead of an executor thread (fixing the `hass.async_create_task` thread-safety `RuntimeError`).

## v1.0.3 - 2027-01-01
- Added `custom_components/passable_energy/brand/` (`icon.png`, `logo.png`, `dark_icon.png`, `dark_logo.png`) so Home Assistant's Marketplace and built-in brand proxy display the custom integration icon.

## v1.0.2 - 2027-01-01
- Changed `billing_cycle_net_kwh` (`sensor.passable_smart_energy_engine_billing_cycle_net_energy`) `state_class` from `SensorStateClass.MEASUREMENT` to `SensorStateClass.TOTAL` to resolve the Home Assistant `energy` device class validation warning.

## v1.0.1 - 2027-01-01
- Replaced placeholder icon with a matching 1024×1024 dark-neon Passable Smart Engine series brand icon and logo suite (`icon.png`, `logo.png`, `brand/`, and `custom_components/passable_energy/`).

## v1.0.0 - 2027-01-01
- Initial unified release consolidating Solar Appliance Advisor, Powerwall 3 Efficiency & Financial Mode Optimizer, Automated National Grid MA Rate R-1 & Amesbury Community Choice Tariff tracking, Local-First SPAN/Tesla telemetry, and bundled `passable-solar-flow-card` v2.0.0.
- Persistent `.storage` ledger for 24-hour non-EV home load profile, Solcast roof calibration EMA, per-cycle Washer/Dryer/Dishwasher EMAs, billing-cycle net-import/export balance, and MA EV Off-Peak Charging credit accrual.
- Automated rate checks via Colonial Power Group (`amesbury`) and Mass.gov DPU Basic Service XLSX (plus optional OpenEI URDB API), eliminating WAF-blocked HTML scraping.
- True Powerwall 3 AC round-trip efficiency modeling (DC pack efficiency at matched `49-51%` SoC over `>= 50 kWh` throughput combined with DC->AC inverter curve and standby tare).
- Financial Powerwall mode optimizer supporting 1:1 monthly net-import billing vs. Schedule Z net-export credit rates with hysteresis, dwell protection, VPP/Storm Watch/outage locks, and local SPAN EV9 pause detection.
- Strict solar appliance auto-start gating (fixing premature morning starts and blocking during EV9 charging) with updated LG 3900-series dial-first Remote Start instructions.
- Bundled `passable-solar-flow-card` v2.0.0 with auto-registered versioned Lovelace resource and optional Energy Engine advisor strip + Solar Forecast modal enhancements.
