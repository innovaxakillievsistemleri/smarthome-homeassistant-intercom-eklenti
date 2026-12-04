"""Tüm entity'lerin ortak temeli."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import IntercomConfigEntry, IntercomCoordinator


class IntercomEntity(CoordinatorEntity[IntercomCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, entry: IntercomConfigEntry, key: str) -> None:
        super().__init__(entry.runtime_data.coordinator)
        driver = entry.runtime_data.driver
        self.driver = driver
        base_id = entry.unique_id or entry.entry_id
        self._attr_unique_id = f"{base_id}_{key}"
        info = driver.info
        connections = set()
        if info and info.mac:
            connections.add((CONNECTION_NETWORK_MAC, info.mac))
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, base_id)},
            connections=connections,
            manufacturer=driver.BRAND_NAME,
            model=info.model if info else None,
            sw_version=info.firmware if info else None,
            serial_number=info.serial if info else None,
            name=entry.title,
            configuration_url=f"http://{driver.host}/" if driver.host else None,
        )

    @property
    def available(self) -> bool:
        return super().available and bool(
            self.coordinator.data and self.coordinator.data.online
        )
