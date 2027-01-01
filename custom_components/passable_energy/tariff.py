"""Tariff calculations, MA net-metering logic, and automated rate checking."""

from __future__ import annotations

import datetime
import io
import logging
import re
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

from .const import (
    DEFAULT_AMESBURY_SUPPLY_URL,
    DEFAULT_EV_OFFPEAK_SUMMER_RATE,
    DEFAULT_EV_OFFPEAK_WINTER_RATE,
    DEFAULT_MASSGOV_BASIC_SERVICE_URL,
    DEFAULT_NET_IMPORT_BUFFER_KWH,
    DEFAULT_OPENEI_API_URL,
    EV_OFFPEAK_END_HOUR,
    EV_OFFPEAK_START_HOUR,
)

_LOGGER = logging.getLogger(__name__)

MIN_VALID_RATE = 0.06
MAX_VALID_RATE = 0.45


def is_ev_offpeak_hour(now_local: datetime.datetime) -> bool:
    """Charge Smart MA off-peak window: 21:00 to 13:00 daily."""
    h = now_local.hour
    return h >= EV_OFFPEAK_START_HOUR or h < EV_OFFPEAK_END_HOUR


def get_ev_offpeak_credit_rate(now_local: datetime.datetime) -> float:
    """Charge Smart MA rebate: $0.05/kWh Jun-Sep, $0.03/kWh Oct-May."""
    return (
        DEFAULT_EV_OFFPEAK_SUMMER_RATE
        if 6 <= now_local.month <= 9
        else DEFAULT_EV_OFFPEAK_WINTER_RATE
    )


def compute_tariff_metrics(
    tariffs: dict[str, Any],
    billing_cycle: dict[str, Any],
    now_local: datetime.datetime,
    daily_non_ev_kwh: float = 20.4,
    avg_daily_solar_kwh: float = 12.0,
    net_import_buffer_kwh: float = DEFAULT_NET_IMPORT_BUFFER_KWH,
) -> dict[str, Any]:
    """Compute effective import, Schedule Z, and marginal export value rates."""
    supply_rate = float(tariffs.get("supply_rate", 0.16761))
    delivery_rate = float(tariffs.get("delivery_rate", 0.24405))
    basic_service_rate = float(tariffs.get("basic_service_rate", 0.17185))
    riders = tariffs.get("delivery_riders") or {}

    dist = float(riders.get("distribution", 0.12500))
    trans = float(riders.get("transmission", 0.05464))
    transition = float(riders.get("transition", -0.00029))

    import_rate = round(supply_rate + delivery_rate, 5)
    schedule_z_rate = round(basic_service_rate + dist + trans + transition, 5)

    imp_kwh = float(billing_cycle.get("imported_kwh", 0.0))
    exp_kwh = float(billing_cycle.get("exported_kwh", 0.0))
    cycle_net_kwh = round(imp_kwh - exp_kwh, 2)

    try:
        p_start = datetime.date.fromisoformat(str(billing_cycle.get("period_start")))
        p_end = datetime.date.fromisoformat(str(billing_cycle.get("period_end")))
    except (TypeError, ValueError):
        p_start = now_local.date()
        p_end = now_local.date() + datetime.timedelta(days=30)

    total_days = max(1, (p_end - p_start).days)
    elapsed_days = max(0.5, min(float(total_days), (now_local.date() - p_start).days + (now_local.hour / 24.0)))
    remaining_days = max(0.0, float(total_days) - elapsed_days)

    # Project end-of-cycle net kWh using observed pace once >= 3 days elapsed,
    # otherwise blend observed pace with baseline estimate.
    observed_net_per_day = cycle_net_kwh / elapsed_days if elapsed_days > 0 else 0.0
    prior_net_per_day = max(0.0, daily_non_ev_kwh - avg_daily_solar_kwh * 0.65)
    weight_obs = min(1.0, elapsed_days / 5.0)
    blended_daily_net = weight_obs * observed_net_per_day + (1.0 - weight_obs) * prior_net_per_day
    projected_cycle_net_kwh = round(cycle_net_kwh + blended_daily_net * remaining_days, 2)

    is_net_import_billing = (
        cycle_net_kwh >= 0.0 and projected_cycle_net_kwh > float(net_import_buffer_kwh)
    ) or (cycle_net_kwh > float(net_import_buffer_kwh))

    if is_net_import_billing:
        effective_export_rate = import_rate
        billing_regime = "1:1 Net Import"
    else:
        effective_export_rate = schedule_z_rate
        billing_regime = "Schedule Z Net Export"

    return {
        "supply_rate": round(supply_rate, 5),
        "delivery_rate": round(delivery_rate, 5),
        "basic_service_rate": round(basic_service_rate, 5),
        "import_rate": import_rate,
        "schedule_z_rate": schedule_z_rate,
        "effective_export_rate": round(effective_export_rate, 5),
        "billing_regime": billing_regime,
        "is_net_import_billing": is_net_import_billing,
        "cycle_net_kwh": cycle_net_kwh,
        "projected_cycle_net_kwh": projected_cycle_net_kwh,
        "cycle_days_elapsed": round(elapsed_days, 1),
        "cycle_days_remaining": round(remaining_days, 1),
        "ev_offpeak_active": is_ev_offpeak_hour(now_local),
        "ev_offpeak_credit_rate": get_ev_offpeak_credit_rate(now_local),
    }


def parse_amesbury_supply_rate_html(html_text: str) -> float | None:
    """Extract the Amesbury Community Choice Standard rate (e.g. $0.16761) from HTML."""
    if not html_text:
        return None
    # Strip tags while keeping spacing so adjacent cells stay readable
    cleaned = re.sub(r"<[^>]+>", " ", html_text)
    cleaned = re.sub(r"\s+", " ", cleaned)

    # Prefer a match tightly scoped to Standard + First Point / kWh
    patterns = [
        r"Standard[^$]{0,180}\$\s*(0\.\d{4,5})\s*(?:/\s*kWh|per\s*kWh)?",
        r"First\s+Point\s+Power[^$]{0,200}\$\s*(0\.\d{4,5})",
        r"\$\s*(0\.\d{5})\s*(?:/\s*kWh|per\s*kWh)",
    ]
    for pat in patterns:
        for match in re.finditer(pat, cleaned, flags=re.IGNORECASE):
            try:
                rate = float(match.group(1))
            except ValueError:
                continue
            if MIN_VALID_RATE <= rate <= MAX_VALID_RATE:
                return round(rate, 5)
    return None


def find_basic_service_xlsx_url(html_text: str, base_url: str = "https://www.mass.gov") -> str | None:
    """Locate the Basic Service Rates XLSX link on the Mass.gov info page."""
    if not html_text:
        return None
    matches = re.findall(
        r'href=["\']([^"\']*basic[^"\']*service[^"\']*\.xlsx[^"\']*)["\']',
        html_text,
        flags=re.IGNORECASE,
    )
    if not matches:
        matches = re.findall(
            r'href=["\']([^"\']*\.xlsx[^"\']*)["\']',
            html_text,
            flags=re.IGNORECASE,
        )
    if not matches:
        return None
    # Prefer /media/.../download or the first match
    url = matches[0]
    if url.startswith("/"):
        return f"{base_url.rstrip('/')}{url}"
    return url


def parse_massgov_basic_service_xlsx(xlsx_bytes: bytes) -> float | None:
    """Parse National Grid / MA Electric Fixed Residential Basic Service rate from XLSX bytes.

    Uses pure stdlib zipfile + xml.etree.ElementTree (zero openpyxl dependency).
    """
    if not xlsx_bytes:
        return None
    try:
        with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf:
            shared_strings: list[str] = []
            if "xl/sharedStrings.xml" in zf.namelist():
                ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in ss_root.iter():
                    if si.tag.endswith("}si") or si.tag == "si":
                        texts = [
                            t.text or ""
                            for t in si.iter()
                            if t.tag.endswith("}t") or t.tag == "t"
                        ]
                        shared_strings.append("".join(texts))

            sheet_names = sorted(
                n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
            )
            candidates: list[float] = []
            for sheet_name in sheet_names:
                root = ET.fromstring(zf.read(sheet_name))
                for row in root.iter():
                    if not (row.tag.endswith("}row") or row.tag == "row"):
                        continue
                    row_vals: list[str] = []
                    for cell in row:
                        ctype = cell.attrib.get("t", "")
                        val_text = ""
                        if ctype == "inlineStr":
                            val_text = "".join(
                                t.text or ""
                                for t in cell.iter()
                                if t.tag.endswith("}t") or t.tag == "t"
                            )
                        else:
                            for ch in cell:
                                if ch.tag.endswith("}v") or ch.tag == "v":
                                    raw = ch.text or ""
                                    if ctype == "s":
                                        try:
                                            val_text = shared_strings[int(raw)]
                                        except (ValueError, IndexError):
                                            val_text = ""
                                    else:
                                        val_text = raw
                                    break
                        if val_text:
                            row_vals.append(val_text.strip())
                    if not row_vals:
                        continue
                    joined = " ".join(row_vals).lower()
                    if any(k in joined for k in ("national grid", "massachusetts electric", "meco")):
                        # Look for plausible cents/kWh (6..45) or $/kWh (0.06..0.45) in the row
                        for token in row_vals:
                            cleaned = token.replace("$", "").replace("¢", "").replace(",", "").strip()
                            try:
                                num = float(cleaned)
                            except ValueError:
                                continue
                            if MIN_VALID_RATE <= num <= MAX_VALID_RATE:
                                candidates.append(round(num, 5))
                            elif 6.0 <= num <= 45.0:
                                candidates.append(round(num / 100.0, 5))
            if candidates:
                # Take the latest entry in the matching rows (spreadsheets are typically chronological)
                return candidates[-1]
    except Exception as err:
        _LOGGER.debug("Failed parsing Mass.gov Basic Service XLSX: %s", err)
    return None


def parse_openei_delivery_rate(payload: dict[str, Any]) -> float | None:
    """Extract flat residential R-1 delivery energy rate from OpenEI URDB JSON response."""
    items = payload.get("items") or []
    for item in items:
        name = str(item.get("name", "")).lower()
        if "r-1" not in name and "regular residential" not in name:
            continue
        sched = item.get("energyratestructure") or []
        if not sched or not isinstance(sched, list):
            continue
        period = sched[0]
        if isinstance(period, list) and period:
            rate = period[0].get("rate")
            adj = period[0].get("adj", 0.0) or 0.0
            try:
                total = float(rate) + float(adj)
            except (TypeError, ValueError):
                continue
            if MIN_VALID_RATE <= total <= MAX_VALID_RATE:
                return round(total, 5)
    return None


async def async_check_rate_updates(
    session: Any,
    tariffs: dict[str, Any],
    *,
    supply_mode: str = "municipal_fixed",
    supply_source_url: str = DEFAULT_AMESBURY_SUPPLY_URL,
    massgov_url: str = DEFAULT_MASSGOV_BASIC_SERVICE_URL,
    openei_api_key: str | None = None,
) -> dict[str, Any]:
    """Fetch official non-WAF tariff sources and return any validated changes.

    Returns dict: {"changes": {field: (old, new)}, "sources": {name: status}, "checked_at": iso}.
    """
    changes: dict[str, tuple[float, float]] = {}
    sources: dict[str, str] = {}
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; PassableSmartEnergyEngine/1.0)",
        "Accept": "text/html,application/xhtml+xml,application/json,*/*;q=0.8",
    }

    # 1. Municipal Aggregation Supply Rate (Colonial Power Group — Amesbury)
    if supply_source_url:
        try:
            async with session.get(supply_source_url, headers=headers, timeout=20) as resp:
                if resp.status == 200:
                    html_text = await resp.text()
                    parsed_supply = parse_amesbury_supply_rate_html(html_text)
                    if parsed_supply is not None:
                        sources["municipal_supply"] = f"ok:{parsed_supply:.5f}"
                        if supply_mode == "municipal_fixed":
                            old = float(tariffs.get("supply_rate", 0.0))
                            if abs(parsed_supply - old) >= 0.0001:
                                tariffs["supply_rate"] = parsed_supply
                                changes["supply_rate"] = (old, parsed_supply)
                    else:
                        sources["municipal_supply"] = "parse_no_match"
                else:
                    sources["municipal_supply"] = f"http_{resp.status}"
        except Exception as err:
            sources["municipal_supply"] = f"error:{type(err).__name__}"

    # 2. Mass.gov DPU Basic Service XLSX (used for Schedule Z export credit formula)
    if massgov_url:
        try:
            async with session.get(massgov_url, headers=headers, timeout=20) as resp:
                if resp.status == 200:
                    page_html = await resp.text()
                    xlsx_url = find_basic_service_xlsx_url(page_html)
                    if xlsx_url:
                        async with session.get(xlsx_url, headers=headers, timeout=30) as xresp:
                            if xresp.status == 200:
                                xlsx_bytes = await xresp.read()
                                parsed_bs = parse_massgov_basic_service_xlsx(xlsx_bytes)
                                if parsed_bs is not None:
                                    sources["massgov_basic_service"] = f"ok:{parsed_bs:.5f}"
                                    old_bs = float(tariffs.get("basic_service_rate", 0.0))
                                    if abs(parsed_bs - old_bs) >= 0.0001:
                                        tariffs["basic_service_rate"] = parsed_bs
                                        changes["basic_service_rate"] = (old_bs, parsed_bs)
                                    if supply_mode == "basic_service":
                                        old_s = float(tariffs.get("supply_rate", 0.0))
                                        if abs(parsed_bs - old_s) >= 0.0001:
                                            tariffs["supply_rate"] = parsed_bs
                                            changes["supply_rate"] = (old_s, parsed_bs)
                                else:
                                    sources["massgov_basic_service"] = "xlsx_no_match"
                            else:
                                sources["massgov_basic_service"] = f"xlsx_http_{xresp.status}"
                    else:
                        sources["massgov_basic_service"] = "no_xlsx_link"
                else:
                    sources["massgov_basic_service"] = f"http_{resp.status}"
        except Exception as err:
            sources["massgov_basic_service"] = f"error:{type(err).__name__}"

    # 3. Optional OpenEI URDB API for National Grid / Massachusetts Electric Co (EIA 11804)
    if openei_api_key and openei_api_key.strip():
        try:
            params = {
                "version": "latest",
                "format": "json",
                "detail": "full",
                "api_key": openei_api_key.strip(),
                "ratesforutility": "Massachusetts Electric Co",
                "sector": "Residential",
                "search": "R-1",
            }
            async with session.get(
                DEFAULT_OPENEI_API_URL, params=params, headers=headers, timeout=20
            ) as resp:
                if resp.status == 200:
                    payload = await resp.json()
                    parsed_del = parse_openei_delivery_rate(payload)
                    if parsed_del is not None:
                        sources["openei_delivery"] = f"ok:{parsed_del:.5f}"
                        old_d = float(tariffs.get("delivery_rate", 0.0))
                        if abs(parsed_del - old_d) >= 0.0001:
                            tariffs["delivery_rate"] = parsed_del
                            changes["delivery_rate"] = (old_d, parsed_del)
                    else:
                        sources["openei_delivery"] = "no_r1_match"
                else:
                    sources["openei_delivery"] = f"http_{resp.status}"
        except Exception as err:
            sources["openei_delivery"] = f"error:{type(err).__name__}"

    checked_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    tariffs["last_rate_check"] = checked_at
    tariffs["last_rate_source_status"] = "; ".join(f"{k}={v}" for k, v in sources.items()) or "none"
    return {"changes": changes, "sources": sources, "checked_at": checked_at}
