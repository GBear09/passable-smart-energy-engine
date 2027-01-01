"""Lightweight Home Assistant mocks for unit testing Passable Smart Energy Engine."""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import sys
from unittest import mock


class MockModule(mock.MagicMock):
    __path__ = []


class FakeStore:
    """In-memory async Store replacement."""

    def __class_getitem__(cls, item):
        return cls

    def __init__(self, hass, version, key):
        self.hass = hass
        self.version = version
        self.key = key
        self._data = None

    async def async_load(self):
        return copy.deepcopy(self._data) if self._data is not None else None

    async def async_save(self, data):
        self._data = copy.deepcopy(data)


def setup_ha_mocks() -> None:
    """Install minimal homeassistant.* mocks into sys.modules."""
    if "homeassistant" in sys.modules and getattr(
        sys.modules["homeassistant"], "_passable_energy_mocked", False
    ):
        return

    ha_root = MockModule()
    ha_root._passable_energy_mocked = True
    helpers_module = MockModule()
    util_module = MockModule()
    components_module = MockModule()

    dt_module = mock.MagicMock()
    dt_module.now = lambda: datetime.now(timezone.utc)
    dt_module.utcnow = lambda: datetime.now(timezone.utc)

    storage_module = mock.MagicMock()
    storage_module.Store = FakeStore

    class FakeCoordinator:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, *args, **kwargs):
            pass

    coord_module = mock.MagicMock()
    coord_module.DataUpdateCoordinator = FakeCoordinator

    helpers_module.storage = storage_module
    helpers_module.update_coordinator = coord_module
    helpers_module.aiohttp_client = mock.MagicMock()
    helpers_module.event = mock.MagicMock()
    helpers_module.start = mock.MagicMock()
    helpers_module.entity_platform = mock.MagicMock()
    helpers_module.device_registry = mock.MagicMock()
    helpers_module.selector = mock.MagicMock()

    util_module.dt = dt_module

    ha_root.components = components_module
    ha_root.config_entries = mock.MagicMock()
    ha_root.const = mock.MagicMock()
    ha_root.core = mock.MagicMock()
    ha_root.core.callback = lambda fn: fn
    ha_root.helpers = helpers_module
    ha_root.util = util_module

    for name, mod in {
        "homeassistant": ha_root,
        "homeassistant.components": components_module,
        "homeassistant.components.websocket_api": mock.MagicMock(),
        "homeassistant.components.sensor": mock.MagicMock(),
        "homeassistant.components.binary_sensor": mock.MagicMock(),
        "homeassistant.components.number": mock.MagicMock(),
        "homeassistant.components.switch": mock.MagicMock(),
        "homeassistant.components.button": mock.MagicMock(),
        "homeassistant.config_entries": ha_root.config_entries,
        "homeassistant.const": ha_root.const,
        "homeassistant.core": ha_root.core,
        "homeassistant.helpers": helpers_module,
        "homeassistant.helpers.storage": storage_module,
        "homeassistant.helpers.update_coordinator": coord_module,
        "homeassistant.helpers.aiohttp_client": helpers_module.aiohttp_client,
        "homeassistant.helpers.event": helpers_module.event,
        "homeassistant.helpers.start": helpers_module.start,
        "homeassistant.helpers.entity_platform": helpers_module.entity_platform,
        "homeassistant.helpers.device_registry": helpers_module.device_registry,
        "homeassistant.helpers.selector": helpers_module.selector,
        "homeassistant.util": util_module,
        "homeassistant.util.dt": dt_module,
    }.items():
        sys.modules[name] = mod

    if "voluptuous" not in sys.modules:
        sys.modules["voluptuous"] = mock.MagicMock()


setup_ha_mocks()
