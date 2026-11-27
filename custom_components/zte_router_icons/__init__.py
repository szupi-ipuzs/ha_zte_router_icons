"""ZTE Router Icons: mirror the status icons from the router's login page."""
from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Icon, ZteRouterApi, ZteRouterError
from .const import CARD_FILE, DOMAIN, SCAN_INTERVAL, URL_BASE

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type ZteConfigEntry = ConfigEntry[ZteCoordinator]


class ZteCoordinator(DataUpdateCoordinator[dict[str, Icon]]):
    def __init__(self, hass: HomeAssistant, entry: ZteConfigEntry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL
        )
        self.api = ZteRouterApi(async_get_clientsession(hass), entry.data[CONF_HOST])

    async def _async_update_data(self) -> dict[str, Icon]:
        try:
            return await self.api.fetch_icons()
        except ZteRouterError as err:
            raise UpdateFailed(str(err)) from err


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the icon images and the Lovelace card, and auto-load the card."""
    here = Path(__file__).parent
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(f"{URL_BASE}/icons", str(here / "icons"), True),
            StaticPathConfig(f"{URL_BASE}/{CARD_FILE}", str(here / "www" / CARD_FILE), False),
        ]
    )
    # Version in the URL so browsers fetch the new card after an update.
    version = (await async_get_integration(hass, DOMAIN)).version
    add_extra_js_url(hass, f"{URL_BASE}/{CARD_FILE}?v={version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ZteConfigEntry) -> bool:
    coordinator = ZteCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZteConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
