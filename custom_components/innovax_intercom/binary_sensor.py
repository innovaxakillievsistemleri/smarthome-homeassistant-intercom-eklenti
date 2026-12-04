"""Bağlantı durumu ve cihaz olaylarından gelen açık/kapalı durumlar."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import SIGNAL_EVENT
from .coordinator import IntercomConfigEntry
from .entity import IntercomEntity
from .events import STATE_PAIRS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    supported = entry.runtime_data.driver.EVENTS
    entities: list[BinarySensorEntity] = [ConnectivitySensor(entry)]
    for key, (on_event, off_event) in STATE_PAIRS.items():
        if on_event in supported and off_event in supported:
            entities.append(EventStateSensor(entry, key, on_event, off_event))
    async_add_entities(entities)


class ConnectivitySensor(IntercomEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: IntercomConfigEntry) -> None:
        super().__init__(entry, "connectivity")

    @property
    def available(self) -> bool:
        # Çevrimdışıyken de "bağlı değil" göstermeli, "kullanılamaz" değil
        return self.coordinator.last_update_success

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data and self.coordinator.data.online)


class EventStateSensor(IntercomEntity, BinarySensorEntity):
    """Röle ya da giriş: açık olayı gelince açık, kapalı olayı gelince kapalı.

    İlk olay gelene kadar durumu bilinmez.
    """

    def __init__(
        self, entry: IntercomConfigEntry, key: str, on_event: str, off_event: str
    ) -> None:
        super().__init__(entry, key)
        self._on_event = on_event
        self._off_event = off_event
        self._signal = f"{SIGNAL_EVENT}_{entry.entry_id}"
        self._attr_translation_key = key
        self._attr_is_on = None
        if key == "relay1":
            # Kilit sınıfında "açık" = kilit açık
            self._attr_device_class = BinarySensorDeviceClass.LOCK

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self._signal, self._on_device_event)
        )

    @callback
    def _on_device_event(self, event: str) -> None:
        if event == self._on_event:
            self._attr_is_on = True
        elif event == self._off_event:
            self._attr_is_on = False
        else:
            return
        self.async_write_ha_state()
