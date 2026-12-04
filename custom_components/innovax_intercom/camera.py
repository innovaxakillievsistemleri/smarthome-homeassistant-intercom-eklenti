"""Kapı kamerası: RTSP akışı HA'nın go2rtc/stream altyapısıyla oynatılır."""

from __future__ import annotations

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.components.ffmpeg import async_get_image
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import IntercomConfigEntry
from .entity import IntercomEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    driver = entry.runtime_data.driver
    if not driver.capabilities.video:
        return
    async_add_entities([IntercomCamera(entry)])


class IntercomCamera(IntercomEntity, Camera):
    _attr_name = None  # cihaz adını kullan
    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(self, entry: IntercomConfigEntry) -> None:
        IntercomEntity.__init__(self, entry, "camera")
        Camera.__init__(self)

    async def stream_source(self) -> str | None:
        urls = await self.driver.stream_urls()
        return urls.main

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        urls = await self.driver.stream_urls()
        # Anlık görüntü için varsa alt akış daha hızlı açılır
        source = urls.sub or urls.main
        if not source:
            return None
        return await async_get_image(
            self.hass,
            source,
            extra_cmd="-rtsp_transport tcp",
            width=width,
            height=height,
        )
