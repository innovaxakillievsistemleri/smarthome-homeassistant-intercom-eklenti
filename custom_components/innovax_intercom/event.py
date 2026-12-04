"""Zil ve diğer anlık olaylar (event entity'leri)."""

from __future__ import annotations

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import SIGNAL_EVENT
from .coordinator import IntercomConfigEntry
from .entity import IntercomEntity
from .events import EV_RING, MOMENTARY_EVENTS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    supported = entry.runtime_data.driver.EVENTS
    entities: list[EventEntity] = []
    if EV_RING in supported:
        entities.append(DoorbellEvent(entry))
    activity = [ev for ev in MOMENTARY_EVENTS if ev in supported]
    if activity:
        entities.append(ActivityEvent(entry, activity))
    async_add_entities(entities)


class _DispatchedEvent(IntercomEntity, EventEntity):
    def __init__(self, entry: IntercomConfigEntry, key: str) -> None:
        super().__init__(entry, key)
        self._signal = f"{SIGNAL_EVENT}_{entry.entry_id}"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self._signal, self._on_device_event)
        )

    @property
    def available(self) -> bool:
        # Olay geldiyse cihaz çalışıyordur; ping kaçırsa bile olayı göster
        return True

    @callback
    def _on_device_event(self, event: str) -> None:
        if event in self.event_types:
            self._trigger_event(event)
            self.async_write_ha_state()


class DoorbellEvent(_DispatchedEvent):
    _attr_device_class = EventDeviceClass.DOORBELL
    _attr_event_types = [EV_RING]
    _attr_translation_key = "doorbell"

    def __init__(self, entry: IntercomConfigEntry) -> None:
        super().__init__(entry, "doorbell")


class ActivityEvent(_DispatchedEvent):
    _attr_translation_key = "activity"

    def __init__(self, entry: IntercomConfigEntry, event_types: list[str]) -> None:
        super().__init__(entry, "activity")
        self._attr_event_types = event_types
