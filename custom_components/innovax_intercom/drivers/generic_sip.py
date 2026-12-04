"""Genel SIP + RTSP sürücüsü.

Herhangi bir marka için yedek seçenek: kullanıcı RTSP adresini ve
(isterse) kapı açma için çağrılacak HTTP adresini kendisi girer.
DNAKE gibi yerli sürücüler bu sınıftan türer ve eksik bilgileri
cihazdan kendisi okur.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from ..const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_RTSP_SUB_URL,
    CONF_RTSP_URL,
    CONF_UNLOCK_METHOD,
    CONF_UNLOCK_URL,
    CONF_USERNAME,
    UNLOCK_METHODS,
)
from ..events import EV_MOTION, EV_RELAY1_CLOSED, EV_RELAY1_OPEN, EV_RING
from .base import (
    RING_ACTION_URL,
    CannotConnect,
    Capabilities,
    FieldSpec,
    IntercomDriver,
    IntercomInfo,
    InvalidAuth,
    NotSupported,
    StreamUrls,
)


@dataclass
class GenericSipDriver(IntercomDriver):
    """Elle girilen RTSP ve kapı açma adresiyle çalışan sürücü."""

    BRAND: ClassVar[str] = "generic_sip"
    BRAND_NAME: ClassVar[str] = "Genel SIP + RTSP"
    FIELDS: ClassVar[tuple[FieldSpec, ...]] = (
        FieldSpec(CONF_HOST),
        FieldSpec(CONF_RTSP_URL, kind="url"),
        FieldSpec(CONF_RTSP_SUB_URL, required=False, kind="url"),
        FieldSpec(CONF_UNLOCK_URL, required=False, kind="url"),
        FieldSpec(
            CONF_UNLOCK_METHOD,
            required=False,
            kind="select",
            default="GET",
            options=UNLOCK_METHODS,
        ),
        FieldSpec(CONF_USERNAME, required=False),
        FieldSpec(CONF_PASSWORD, required=False, kind="password"),
    )
    # Cihaz olay anında bir adres çağırabiliyorsa (action URL) kullanılır
    EVENTS: ClassVar[dict[str, str]] = {
        EV_RING: "Zil butonuna basıldı",
        EV_RELAY1_OPEN: "Röle 1 açıldı",
        EV_RELAY1_CLOSED: "Röle 1 kapandı",
        EV_MOTION: "Hareket algılandı",
    }

    @property
    def capabilities(self) -> Capabilities:
        return Capabilities(
            ring_source=RING_ACTION_URL,
            two_way_audio=False,
            relay_count=1 if self.config.get(CONF_UNLOCK_URL) else 0,
            video=bool(self.config.get(CONF_RTSP_URL)),
        )

    async def probe(self) -> IntercomInfo:
        rtsp = self.config.get(CONF_RTSP_URL)
        if rtsp:
            host, port = self._port_of(rtsp, 554)
            if not await self._tcp_reachable(host or self.host, port):
                raise CannotConnect(f"RTSP portuna ulaşılamadı: {host}:{port}")
        elif not await self._tcp_reachable(self.host, 80):
            raise CannotConnect(f"Cihaza ulaşılamadı: {self.host}")
        self.info = IntercomInfo(brand=self.BRAND)
        return self.info

    async def ping(self) -> bool:
        rtsp = self.config.get(CONF_RTSP_URL)
        if rtsp:
            host, port = self._port_of(rtsp, 554)
            return await self._tcp_reachable(host or self.host, port)
        return await self._tcp_reachable(self.host, 80)

    async def stream_urls(self) -> StreamUrls:
        return StreamUrls(
            main=self.config.get(CONF_RTSP_URL) or None,
            sub=self.config.get(CONF_RTSP_SUB_URL) or None,
        )

    async def unlock(self, relay: int = 1) -> None:
        url = self.config.get(CONF_UNLOCK_URL)
        if not url:
            raise NotSupported("Kapı açma adresi girilmemiş")
        method = (self.config.get(CONF_UNLOCK_METHOD) or "GET").upper()
        status, _body = await self._http(method, url)
        if status in (401, 403):
            raise InvalidAuth(f"Kapı açma isteği reddedildi ({status})")
        if status >= 400:
            raise CannotConnect(f"Kapı açma isteği başarısız ({status})")
