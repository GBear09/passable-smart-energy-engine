"""Passable Smart Energy Engine integration setup & bundled card registration."""

from __future__ import annotations

import datetime
import json
import logging
import pathlib
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant, ServiceCall, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started

from .const import (
    DOMAIN,
    FRONTEND_URL_PATH,
    PLATFORMS,
    SERVICE_RECALCULATE,
    SERVICE_REFRESH_RATES,
    SERVICE_RESET_BILLING_CYCLE,
    SERVICE_START_APPLIANCE,
)
from .coordinator import PassableEnergyCoordinator
from .websocket import async_register_websocket_commands

_LOGGER = logging.getLogger(__name__)


def _get_integration_version() -> str:
    try:
        manifest_path = pathlib.Path(__file__).parent / "manifest.json"
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return str(data.get("version", "1.0.0"))
    except Exception:
        return "1.0.0"


async def _async_register_lovelace_resource(hass: HomeAssistant, version: str) -> None:
    """Register/version-bump bundled passable-solar-flow-card and clean up legacy standalone duplicates."""
    try:
        lovelace = hass.data.get("lovelace")
        if not lovelace:
            domain_data = hass.data.setdefault(DOMAIN, {})
            if not domain_data.get("lovelace_listener_scheduled"):
                domain_data["lovelace_listener_scheduled"] = True

                @callback
                def _on_started(_event: Event) -> None:
                    hass.async_create_task(_async_register_lovelace_resource(hass, version))

                hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _on_started)
            return

        resources = getattr(lovelace, "resources", None)
        if not resources or not hasattr(resources, "async_create_item"):
            return

        if not resources.loaded:
            await resources.async_load()

        url_path = f"{FRONTEND_URL_PATH}?v={version}"
        found_bundled = False
        for resource in list(resources.async_items()):
            existing_url = str(resource.get("url", ""))
            res_id = resource.get("id")
            if existing_url.startswith(FRONTEND_URL_PATH):
                found_bundled = True
                if (
                    existing_url != url_path
                    and res_id is not None
                    and hasattr(resources, "async_update_item")
                ):
                    await resources.async_update_item(
                        res_id, {"res_type": "module", "url": url_path}
                    )
                    _LOGGER.info("Updated Passable Solar Flow Card resource: %s", url_path)
            elif (
                "passable-solar-flow-card/passable-solar-flow-card.js" in existing_url
                and res_id is not None
                and hasattr(resources, "async_delete_item")
            ):
                try:
                    await resources.async_delete_item(res_id)
                    _LOGGER.info(
                        "Removed legacy standalone Solar Flow card resource: %s", existing_url
                    )
                except Exception as del_err:
                    _LOGGER.debug("Could not remove legacy resource %s: %s", existing_url, del_err)

        if not found_bundled:
            await resources.async_create_item({"res_type": "module", "url": url_path})
            _LOGGER.info("Registered bundled Passable Solar Flow Card resource: %s", url_path)
    except Exception as err:
        _LOGGER.debug("Could not automatically register Passable Solar Flow Card resource: %s", err)


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Register static frontend path for the bundled passable-solar-flow-card."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("frontend_registered"):
        return

    card_path = pathlib.Path(__file__).parent / "frontend" / "passable-solar-flow-card.js"
    if not await hass.async_add_executor_job(card_path.is_file):
        _LOGGER.warning("Bundled Passable Solar Flow Card not found at %s", card_path)
        return

    try:
        from homeassistant.components.http import StaticPathConfig

        await hass.http.async_register_static_paths(
            [StaticPathConfig(FRONTEND_URL_PATH, str(card_path), cache_headers=False)]
        )
        domain_data["frontend_registered"] = True
        _LOGGER.info("Passable Solar Flow Card registered at %s", FRONTEND_URL_PATH)
    except Exception:
        try:
            hass.http.register_static_path(FRONTEND_URL_PATH, str(card_path), cache_headers=False)
            domain_data["frontend_registered"] = True
            _LOGGER.info("Passable Solar Flow Card registered at %s (legacy)", FRONTEND_URL_PATH)
        except Exception as legacy_err:
            _LOGGER.error("Failed to register Solar Flow card static path: %s", legacy_err)
            return

    version = await hass.async_add_executor_job(_get_integration_version)
    hass.async_create_task(_async_register_lovelace_resource(hass, version))


def _iter_coordinators(hass: HomeAssistant) -> list[PassableEnergyCoordinator]:
    return [
        val
        for val in hass.data.get(DOMAIN, {}).values()
        if isinstance(val, PassableEnergyCoordinator)
    ]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Passable Smart Energy Engine from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    coordinator = PassableEnergyCoordinator(hass=hass, entry=entry)
    await coordinator.async_initialize()
    coordinator.async_setup_listeners()

    await _async_register_frontend(hass)
    async_register_websocket_commands(hass)

    entry.runtime_data = coordinator
    hass.data[DOMAIN][entry.entry_id] = coordinator
    entry.async_on_unload(coordinator.async_unload)

    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Weekly automatic rate check (only when auto_update_rates switch is enabled)
    async def _weekly_rate_check(_now: Any) -> None:
        if coordinator.storage.data["settings"].get("auto_update_rates", True):
            await coordinator.async_refresh_rates()

    entry.async_on_unload(
        async_track_time_interval(hass, _weekly_rate_check, datetime.timedelta(days=7))
    )

    # Enable actuation (mode switching, auto-start, daily notifications) only once HA has started
    async def _enable_actuation(_hass: HomeAssistant) -> None:
        coordinator.actuation_enabled = True
        await coordinator.async_request_refresh()

    if unsub_started := async_at_started(hass, _enable_actuation):
        entry.async_on_unload(unsub_started)

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    # Register domain services
    async def handle_refresh_rates(_call: ServiceCall) -> None:
        for coord in _iter_coordinators(hass):
            await coord.async_refresh_rates()

    async def handle_recalculate(_call: ServiceCall) -> None:
        for coord in _iter_coordinators(hass):
            await coord.async_request_refresh()

    async def handle_start_appliance(call: ServiceCall) -> None:
        appliance = str(call.data.get("appliance", "")).strip().lower()
        for coord in _iter_coordinators(hass):
            await coord.async_verified_start_appliance(appliance)

    async def handle_reset_billing_cycle(_call: ServiceCall) -> None:
        for coord in _iter_coordinators(hass):
            await coord.async_reset_billing_cycle()

    for svc_name, handler in (
        (SERVICE_REFRESH_RATES, handle_refresh_rates),
        (SERVICE_RECALCULATE, handle_recalculate),
        (SERVICE_START_APPLIANCE, handle_start_appliance),
        (SERVICE_RESET_BILLING_CYCLE, handle_reset_billing_cycle),
    ):
        if not hass.services.has_service(DOMAIN, svc_name):
            hass.services.async_register(DOMAIN, svc_name, handler)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry and flush persistent storage."""
    coordinator: PassableEnergyCoordinator | None = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if coordinator:
        await coordinator.storage.async_save(force=True)
        coordinator.async_unload()

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)

    if not _iter_coordinators(hass):
        for svc_name in (
            SERVICE_REFRESH_RATES,
            SERVICE_RECALCULATE,
            SERVICE_START_APPLIANCE,
            SERVICE_RESET_BILLING_CYCLE,
        ):
            if hass.services.has_service(DOMAIN, svc_name):
                hass.services.async_remove(DOMAIN, svc_name)

    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)
