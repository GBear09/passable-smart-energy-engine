# Passable Smart Energy Engine

Unified Home Assistant custom integration for solar curve forecasting, Powerwall 3 efficiency & financial mode optimization, automated National Grid MA Rate R-1 + municipal aggregation tariff tracking, EV off-peak rebate accrual, verified LG ThinQ solar appliance auto-start, and the bundled **Passable Solar Flow Card** (`v2.0.0`).

## Features

- **Local-First SPAN + Tesla Fleet Telemetry:** Prefers local LAN SPAN Panel sensors (`PV`, `Home Load`, `Grid`, `Battery Power`, `SoC`, `EV9`) with seamless fallback to Tesla Fleet (`my_home_*`), keeping outage conservation accurate even during WAN loss.
- **Restart-Proof `.storage` Learning:** Persists a 24-bin hourly non-EV home load profile, Solcast seasonal roof-calibration ratio, per-cycle Washer/Dryer/Dishwasher kWh & duration EMAs, billing-cycle import/export ledger, and Powerwall efficiency baselines across restarts.
- **Automated Utility Rate Engine:** Pre-seeded with National Grid MA Rate R-1 delivery riders (`$0.24405/kWh` + `$10.00/mo` customer charge), Amesbury Community Choice / First Point Power supply (`$0.16761/kWh`), and National Grid Basic Service (`$0.17185/kWh` for Schedule Z credits). Checks Colonial Power Group, Mass.gov DPU Basic Service XLSX, and optional OpenEI URDB API weekly with sanity validation and rate-change alerts.
- **Financial Powerwall 3 Mode Optimizer:** Models 1:1 monthly net-import billing vs. Schedule Z net-export credits against effective AC round-trip efficiency (DC pack + DC->AC inverter load curve + idle tare). Includes hysteresis, dwell time, Storm Watch/outage/VPP non-interference locks, and local SPAN EV9 charging pause (unaffected by `kia_uvo` cloud dropouts).
- **MA EV Off-Peak Charging Tracking:** Accrues Charge Smart MA rebates (`$0.03/kWh` Oct-May, `$0.05/kWh` Jun-Sep for `21:00-13:00` charging) and warns when charging during on-peak hours (`13:00-21:00`).
- **Calibrated Solcast Curve & Optimal Appliance Window:** Uses Solcast 30-minute `detailedForecast` intervals against the learned hourly load curve to pick the true high-surplus window, compute practical laundry/dishwasher capacity, and send a once-daily morning/crossover notification.
- **Hardened LG ThinQ Verified Auto-Start:** Per-appliance enable switches, strict window/PV/EV9 gating, 2-attempt verified start, and dial-first WM3900HWA / DLEX3900W Remote Start instructions.
- **Bundled `passable-solar-flow-card` v2.0.0:** Automatically serves `/passable_energy_frontend/passable-solar-flow-card.js?v=<version>` and cleans up legacy standalone card Lovelace resources. Displays optional Energy Engine PW3 strategy and Optimal Solar Window chips plus Forecast modal enhancements.

## Installation (HACS / Marketplace)

1. Open **HACS / Marketplace** in Home Assistant.
2. Add custom repository: `https://github.com/GBear09/passable-smart-energy-engine` (Category: **Integration**).
3. Install **Passable Smart Energy Engine** and restart Home Assistant.
4. Go to **Settings -> Devices & Services -> Add Integration** and search for **Passable Smart Energy Engine**.

## Services

- `passable_energy.refresh_rates` — Immediately check Colonial Power Group, Mass.gov Basic Service XLSX, and optional OpenEI API for tariff updates.
- `passable_energy.recalculate` — Force an immediate telemetry, forecast curve, efficiency, and mode-strategy evaluation.
- `passable_energy.start_appliance` — Run verified 2-attempt start for `washer` or `dryer`.
- `passable_energy.reset_billing_cycle` — Manually reset billing-cycle counters.

## License

MIT — Copyright (c) 2027 GBear09
