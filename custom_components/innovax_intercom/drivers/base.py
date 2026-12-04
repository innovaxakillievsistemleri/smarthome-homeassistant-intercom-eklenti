"""Marka sürücüleri için ortak arayüz.

Markaya özgü her şey (cihazı tanıma, giriş, kapı açma, akış adresleri,
cihazı HA'ya yönlendirme) bir sürücü sınıfında durur. SIP/RTP motoru,
entity'ler, kart ve bildirimler tüm markalarda ortaktır.

Bu modül Home Assistant'a bağımlı değildir; böylece sürücüler HA
kurulmadan da test edilebilir. HTTP için dışarıdan bir aiohttp
ClientSession (ya da aynı arayüze sahip bir nesne) verilir.
"""

from __future__ import annotations

import asyncio
import base64
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, ClassVar
from urllib.parse import urlsplit

from ..const import NETWORK_TIMEOUT


class DriverError(Exception):
    """Sürücü hatalarının temel sınıfı."""


class CannotConnect(DriverError):
    """Cihaza ulaşılamadı."""


class InvalidAuth(DriverError):
    """Kullanıcı adı ya da şifre hatalı."""


class WrongBrand(DriverError):
    """Adresteki cihaz seçilen markaya ait değil."""


class NotSupported(DriverError):
    """Bu sürücü ya da cihaz istenen özelliği desteklemiyor."""


# Zil olayının kaynağı
RING_SIP = "sip"  # cihaz HA'yı SIP ile arar
RING_HTTP_EVENT = "http_event"  # cihazın HTTP olay akışı dinlenir
RING_ACTION_URL = "action_url"  # cihaz zil anında HA'daki bir adresi çağırır
RING_HA_ENTITY = "ha_entity"  # köprü sürücüleri: başka bir entegrasyonun entity'si
RING_NONE = "none"


@dataclass(frozen=True)
class FieldSpec:
    """Kurulum formunda sorulacak bir alan."""

    key: str
    required: bool = True
    kind: str = "text"  # text | password | url | select
    default: Any = None
    options: tuple[str, ...] = ()


@dataclass(frozen=True)
class IntercomInfo:
    """probe() sonucu: cihazın kimliği."""

    brand: str
    model: str | None = None
    mac: str | None = None
    firmware: str | None = None
    serial: str | None = None


@dataclass(frozen=True)
class Capabilities:
    """Cihazın desteklediği özellikler; popup'ta görünecek butonları belirler."""

    ring_source: str = RING_NONE
    two_way_audio: bool = False
    relay_count: int = 0
    lock_state: bool = False
    video: bool = True


@dataclass(frozen=True)
class StreamUrls:
    """RTSP ana ve (varsa) alt akış adresleri."""

    main: str | None
    sub: str | None = None


@dataclass
class IntercomDriver(ABC):
    """Tüm marka sürücülerinin uyguladığı arayüz."""

    BRAND: ClassVar[str]
    BRAND_NAME: ClassVar[str]
    # native: cihazla doğrudan konuşur; bridge: HA'daki başka bir entegrasyonu kullanır
    KIND: ClassVar[str] = "native"
    # Sürücü henüz gerçek cihazla doğrulanmadıysa kurulumda "deneysel" yazar
    EXPERIMENTAL: ClassVar[bool] = False
    FIELDS: ClassVar[tuple[FieldSpec, ...]] = ()
    # Cihazın HA'ya bildirebildiği olaylar: ortak olay anahtarı -> cihazın
    # kendi arayüzündeki olay adı (kullanıcıya hangi satıra hangi adresi
    # yazacağını göstermek için)
    EVENTS: ClassVar[dict[str, str]] = {}

    config: Mapping[str, Any]
    session: Any = None  # aiohttp.ClientSession benzeri
    info: IntercomInfo | None = field(default=None, init=False)

    # --- Yardımcılar -------------------------------------------------------

    @property
    def host(self) -> str:
        return str(self.config.get("host", "")).strip()

    def _basic_auth_header(self) -> dict[str, str]:
        user = self.config.get("username") or ""
        password = self.config.get("password") or ""
        if not user:
            return {}
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        return {"Authorization": f"Basic {token}"}

    async def _tcp_reachable(self, host: str, port: int) -> bool:
        try:
            _reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout=NETWORK_TIMEOUT
            )
        except (OSError, asyncio.TimeoutError):
            return False
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass
        return True

    async def _http(
        self, method: str, url: str, *, auth: bool = True, **kwargs: Any
    ) -> tuple[int, str]:
        """HTTP isteği gönderir, (durum kodu, gövde) döner."""
        if self.session is None:
            raise CannotConnect("HTTP oturumu yok")
        headers = dict(kwargs.pop("headers", {}) or {})
        if auth:
            headers.update(self._basic_auth_header())
        try:
            async with asyncio.timeout(NETWORK_TIMEOUT):
                async with self.session.request(
                    method, url, headers=headers, **kwargs
                ) as resp:
                    body = await resp.text(errors="replace")
                    return resp.status, body
        except (OSError, asyncio.TimeoutError) as err:
            raise CannotConnect(str(err)) from err
        except Exception as err:  # aiohttp.ClientError vb.
            if err.__class__.__name__.startswith("Client"):
                raise CannotConnect(str(err)) from err
            raise

    @staticmethod
    def _port_of(url: str, default: int) -> tuple[str, int]:
        parts = urlsplit(url)
        return parts.hostname or "", parts.port or default

    # --- Sürücülerin uygulayacağı arayüz ------------------------------------

    @abstractmethod
    async def probe(self) -> IntercomInfo:
        """Cihazı tanır. Hatalıysa CannotConnect/InvalidAuth/WrongBrand fırlatır."""

    @property
    @abstractmethod
    def capabilities(self) -> Capabilities:
        """Cihazın desteklediği özellikler."""

    async def ping(self) -> bool:
        """Cihaz çevrimiçi mi."""
        return await self._tcp_reachable(self.host, 80)

    async def stream_urls(self) -> StreamUrls:
        return StreamUrls(main=None)

    async def unlock(self, relay: int = 1) -> None:
        raise NotSupported("Bu cihazda kapı açma tanımlı değil")

    async def configure(self, ha_ip: str, sip_port: int) -> None:
        """Cihazın zil olayını HA'ya yönlendirir (0.2 aşaması)."""
        raise NotSupported("Bu sürücü cihazı otomatik yapılandırmıyor")

    def unique_id(self) -> str:
        """Config entry kimliği: MAC varsa MAC, yoksa marka + adres."""
        if self.info and self.info.mac:
            return self.info.mac.lower().replace("-", ":")
        return f"{self.BRAND}_{self.host}"
