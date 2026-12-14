"""SIP köprüsü: tarayıcıdaki sip_core (JsSIP) ile Asterisk arasında websocket.

Neden: sip_core, Asterisk'e Supervisor ingress üzerinden bağlanır (yalnız
yöneticiler) ya da HA'nın imzalı yoluyla (auth/sign_path). İmzalı yolun sırrı HA
her açıldığında yenilenir; tabletler eski adresle tekrar bağlanmaya çalışır ve
zil, sayfa yenilenene kadar çalmaz. Bu köprü, diskte saklanan kendi sırrıyla
imzalanmış, kullanıcıya özel ve süresiz bir anahtar kullanır: HA yeniden
başlasa da güncellense de tarayıcı aynı adresle yeniden bağlanır.

Tarayıcı tarafı: www/innovax_sip.js her sayfaya otomatik yüklenir, sip_core'un
bağlantı adresini bu köprüye çevirir ve bağlantı uzun süre koparsa yeni anahtar alır.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from pathlib import Path
from typing import Any

from aiohttp import WSMsgType, web
import voluptuous as vol

from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.components.http.ban import process_wrong_login
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.storage import Store

from .const import (
    DOMAIN,
    SIP_JS_URL,
    SIP_JS_VERSION,
    SIP_STATIC_PATH,
    SIP_WS_PATH,
)
from .sip_token import make_token, new_secret, verify_token

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = f"{DOMAIN}.sip_bridge"
STORAGE_VERSION = 1
DATA_BRIDGE = f"{DOMAIN}_sip_bridge"
SERVICE_ROTATE = "rotate_sip_key"


class SipBridge:
    """İmza sırrını ve Asterisk adresini tutar."""

    def __init__(self, hass: HomeAssistant, asterisk_url: str) -> None:
        self.hass = hass
        self.asterisk_url = asterisk_url
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self.secret = ""

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.secret = data.get("secret") or ""
        if not self.secret:
            await self.async_rotate()

    async def async_rotate(self) -> None:
        self.secret = new_secret()
        await self._store.async_save({"secret": self.secret})

    async def async_user_for(self, token: str | None):
        """Anahtar geçerli ve kullanıcı etkinse kullanıcıyı döndürür."""
        user_id = verify_token(self.secret, token)
        if user_id is None:
            return None
        user = await self.hass.auth.async_get_user(user_id)
        if user is None or not user.is_active:
            return None
        return user


async def async_setup_sip_bridge(hass: HomeAssistant, asterisk_url: str) -> None:
    """Köprüyü kurar (alan adı başına bir kez)."""
    if DATA_BRIDGE in hass.data:
        return
    bridge = SipBridge(hass, asterisk_url)
    await bridge.async_load()
    hass.data[DATA_BRIDGE] = bridge

    hass.http.register_view(SipWsProxyView(bridge))
    websocket_api.async_register_command(hass, ws_sip_url)

    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                SIP_STATIC_PATH,
                str(Path(__file__).parent / "www"),
                cache_headers=False,
            )
        ]
    )
    # Sürüm yerine dosya özeti: JS her değiştiğinde tarayıcı önbelleği kendiliğinden aşılır
    js_hash = await hass.async_add_executor_job(_file_hash, Path(__file__).parent / "www" / "innovax_sip.js")
    frontend.add_extra_js_url(hass, f"{SIP_JS_URL}?v={js_hash or SIP_JS_VERSION}")

    async def _rotate(call: ServiceCall) -> None:
        await bridge.async_rotate()
        _LOGGER.warning(
            "SIP köprüsü anahtarı yenilendi; açık paneller yeni anahtarı kendileri alır"
        )

    async_register_admin_service(hass, DOMAIN, SERVICE_ROTATE, _rotate)
    _LOGGER.debug("SIP köprüsü hazır: %s -> %s", SIP_WS_PATH, asterisk_url)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/sip_ws_url"})
@callback
def ws_sip_url(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Oturum açmış kullanıcıya köprü adresini (göreli yol) verir."""
    bridge: SipBridge = hass.data[DATA_BRIDGE]
    token = make_token(bridge.secret, connection.user.id)
    connection.send_result(msg["id"], {"path": f"{SIP_WS_PATH}?token={token}"})


class SipWsProxyView(HomeAssistantView):
    """Tarayıcı <-> Asterisk websocket köprüsü. Kimlik: ?token= (HA oturumu gerekmez)."""

    url = SIP_WS_PATH
    name = f"api:{DOMAIN}:sip_ws"
    requires_auth = False

    def __init__(self, bridge: SipBridge) -> None:
        self._bridge = bridge

    async def get(self, request: web.Request) -> web.StreamResponse:
        user = await self._bridge.async_user_for(request.query.get("token"))
        if user is None:
            # HA'nın hatalı giriş sayacına işlenir (bildirim + ip_ban kuralları)
            await process_wrong_login(request)
            raise web.HTTPUnauthorized

        browser = web.WebSocketResponse(protocols=("sip",), heartbeat=None, max_msg_size=0)
        await browser.prepare(request)
        session = async_get_clientsession(request.app["hass"], verify_ssl=False)
        try:
            async with session.ws_connect(
                self._bridge.asterisk_url,
                protocols=("sip",),
                heartbeat=None,
                max_msg_size=0,
            ) as asterisk:
                tasks = [
                    asyncio.ensure_future(_pump(browser, asterisk)),
                    asyncio.ensure_future(_pump(asterisk, browser)),
                ]
                _done, pending = await asyncio.wait(
                    tasks, return_when=asyncio.FIRST_COMPLETED
                )
                for task in pending:
                    task.cancel()
        except Exception as err:  # noqa: BLE001 - bağlantı hatası tarayıcıya kapanma olarak döner
            _LOGGER.warning("SIP köprüsü (%s): %s", user.name, err)
        finally:
            await browser.close()
        return browser


def _file_hash(path: Path) -> str:
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()[:10]
    except OSError:
        return ""


async def _pump(src, dst) -> None:
    async for msg in src:
        if msg.type == WSMsgType.TEXT:
            await dst.send_str(msg.data)
        elif msg.type == WSMsgType.BINARY:
            await dst.send_bytes(msg.data)
        else:
            break
