from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ZteConfigEntry, ZteCoordinator
from .api import ICON_ORDER
from .const import DOMAIN, URL_BASE

NAMES = {
    "signal": ("Signal", "mdi:signal-cellular-3"),
    "network_type": ("Network type", "mdi:signal-4g"),
    "wan": ("WAN", "mdi:swap-vertical"),
    "sim": ("SIM", "mdi:sim"),
    "ethernet": ("Ethernet WAN", "mdi:ethernet"),
    "wifi": ("Wi-Fi", "mdi:wifi"),
    "voice": ("Voice", "mdi:phone"),
    "sms": ("SMS", "mdi:message-text"),
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ZteConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(ZteIconSensor(coordinator, entry, key) for key in ICON_ORDER)


class ZteIconSensor(CoordinatorEntity[ZteCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: ZteCoordinator, entry: ZteConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_name, self._attr_icon = NAMES[key]
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name="ZTE Router", manufacturer="ZTE"
        )

    @property
    def _icon(self):
        return self.coordinator.data[self._key]

    @property
    def native_value(self) -> Any:
        return self._icon.state

    @property
    def entity_picture(self) -> str | None:
        image = self._icon.image
        return f"{URL_BASE}/icons/{image}" if image else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        icon = self._icon
        return {
            "zte_icon": icon.key,
            "visible": icon.visible,  # whether the router's login page shows it
            "tooltip": icon.tooltip,
            "text": icon.text,
            **icon.attributes,
        }
