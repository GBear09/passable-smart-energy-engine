"""WebSocket API for Passable Smart Energy Engine & bundled solar flow card."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN


@callback
def async_register_websocket_commands(hass: HomeAssistant) -> None:
    """Register WebSocket commands once per Home Assistant instance."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("ws_registered"):
        return
    websocket_api.async_register_command(hass, ws_get_summary)
    domain_data["ws_registered"] = True


@websocket_api.websocket_command(
    {
        vol.Required("type"): "passable_energy/get_summary",
    }
)
@websocket_api.async_response
async def ws_get_summary(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return structured live energy advisor, tariff, efficiency, and calibrated curve."""
    coord = None
    for val in hass.data.get(DOMAIN, {}).values():
        if hasattr(val, "data") and hasattr(val, "storage"):
            coord = val
            break

    if coord is None or not coord.data:
        connection.send_result(msg["id"], {"available": False})
        return

    fc = dict(coord.data.get("forecast") or {})
    fc.pop("window_start_dt", None)
    fc.pop("window_end_dt", None)
    fc.pop("sunset_dt", None)

    connection.send_result(
        msg["id"],
        {
            "available": True,
            "telemetry": coord.data.get("telemetry"),
            "tariff": coord.data.get("tariff"),
            "billing_cycle": coord.data.get("billing_cycle"),
            "efficiency": coord.data.get("efficiency"),
            "strategy": coord.data.get("strategy"),
            "appliances": coord.data.get("appliances"),
            "forecast": fc,
            "vpp_event_active": coord.data.get("vpp_event_active"),
            "storm_watch_active": coord.data.get("storm_watch_active"),
            "ev_charging_active": coord.data.get("ev_charging_active"),
            "ev_charging_on_peak_warning": coord.data.get("ev_charging_on_peak_warning"),
        },
    )
