"""DNAKE sürücüsü (ilk hedef: C112).

Kaynak: DNAKE C112 Kullanım Kılavuzu V3.3 ve DNAKE destek sitesi.

Kılavuzdan doğrulananlar:
* Web arayüzü varsayılan hesabı admin / 123456.
* Advanced > HTTP Event: her olaya bir Action URL yazılabilir. "Push Call
  Button" (zil), "Make Call", "Hang Up", "Relay 1 Triggered/Closed",
  "Input 1/2 Triggered/Closed", "Valid/Invalid Card Read", "QR Code Read",
  "Motion Detection". Zil olayı SIP gerekmeden bu yolla HA'ya gelir.
* Advanced > Video > Video Stream Setting: RTSP akışı buradan açılır ve
  RTSP'nin kendi kullanıcı adı/şifresi burada ayarlanır.
* RTSP formatı (DNAKE destek): rtsp://admin:123456@IP:8554/ch01
* Intercom > Ring Group > Call Concierge URL: "sip:<IP>" ile doğrudan IP
  araması (0.4 konuşma aşamasında HA'ya yönlendirilecek).
* Röle: 1 dahili röle, RS485 ile harici röle modülü. Görüşmede DTMF ile
  açma: Röle 1 "#", Röle 2 "0".
* Access > Open Relay via HTTP açılırsa röle HTTP ile tetiklenebilir.

DNAKE destek makalesinden (CGI ile röle açma):
  http://IP/cgi-bin/webapi.cgi?api=unlock&index=<röle-1>&username=admin
  &password=<şifrenin MD5 özeti>
  index: Röle 1 = 0, Röle 2 = 1, Röle 3 = 2. Başarılı yanıt: "200".
  "Open relay via HTTP" açık olmalı; HA ile cihaz aynı alt ağda olmalı.

Hâlâ eksik (TODO(HAR)): web arayüzüne giriş isteği, bilgi sayfasından
MAC/firmware okuma ve ayarları kaydetme isteği.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import ClassVar
from urllib.parse import quote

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
from ..events import (
    EV_CALL_START,
    EV_CARD_INVALID,
    EV_CARD_VALID,
    EV_HANG_UP,
    EV_INPUT1_OFF,
    EV_INPUT1_ON,
    EV_INPUT2_OFF,
    EV_INPUT2_ON,
    EV_MOTION,
    EV_QR_CODE,
    EV_RELAY1_CLOSED,
    EV_RELAY1_OPEN,
    EV_RING,
)
from .base import (
    RING_ACTION_URL,
    CannotConnect,
    Capabilities,
    FieldSpec,
    IntercomInfo,
    InvalidAuth,
    StreamUrls,
)
from .generic_sip import GenericSipDriver

_FINGERPRINT = re.compile(r"dnake", re.IGNORECASE)

RTSP_PORT = 8554
RTSP_PATH = "/ch01"
DEFAULT_USERNAME = "admin"


@dataclass
class DnakeDriver(GenericSipDriver):
    """DNAKE kapı üniteleri."""

    BRAND: ClassVar[str] = "dnake"
    BRAND_NAME: ClassVar[str] = "DNAKE"
    EXPERIMENTAL: ClassVar[bool] = True
    FIELDS: ClassVar[tuple[FieldSpec, ...]] = (
        FieldSpec(CONF_HOST),
        FieldSpec(CONF_USERNAME, default=DEFAULT_USERNAME),
        FieldSpec(CONF_PASSWORD, kind="password"),
        # Boş bırakılırsa rtsp://kullanıcı:şifre@IP:8554/ch01 kullanılır
        FieldSpec(CONF_RTSP_URL, required=False, kind="url"),
        FieldSpec(CONF_RTSP_SUB_URL, required=False, kind="url"),
        # Boş bırakılırsa DNAKE'in CGI komutu kullanılır (webapi.cgi?api=unlock)
        FieldSpec(CONF_UNLOCK_URL, required=False, kind="url"),
        FieldSpec(
            CONF_UNLOCK_METHOD,
            required=False,
            kind="select",
            default="GET",
            options=UNLOCK_METHODS,
        ),
    )
    # Ortak olay anahtarı -> C112 web arayüzündeki (Advanced > HTTP Event) satır adı
    EVENTS: ClassVar[dict[str, str]] = {
        EV_RING: "Push Call Button",
        EV_CALL_START: "Make Call",
        EV_HANG_UP: "Hang Up",
        EV_RELAY1_OPEN: "Relay 1 Triggered",
        EV_RELAY1_CLOSED: "Relay 1 Closed",
        EV_INPUT1_ON: "Input 1 Triggered",
        EV_INPUT1_OFF: "Input 1 Closed",
        EV_INPUT2_ON: "Input 2 Triggered",
        EV_INPUT2_OFF: "Input 2 Closed",
        EV_CARD_VALID: "Valid Card Read",
        EV_CARD_INVALID: "Invalid Card Read",
        EV_QR_CODE: "QR Code Read",
        EV_MOTION: "Motion Detection",
    }

    fingerprint_found: bool = field(default=False, init=False)

    @property
    def capabilities(self) -> Capabilities:
        return Capabilities(
            ring_source=RING_ACTION_URL,  # HTTP Event > Push Call Button
            two_way_audio=True,  # 0.4: SIP/RTP motoru
            relay_count=1,
            lock_state=True,  # Relay 1 Triggered/Closed olaylarından
            video=True,
        )

    def default_rtsp_url(self) -> str:
        user = self.config.get(CONF_USERNAME) or DEFAULT_USERNAME
        password = self.config.get(CONF_PASSWORD) or ""
        cred = quote(user, safe="")
        if password:
            cred += ":" + quote(password, safe="")
        return f"rtsp://{cred}@{self.host}:{RTSP_PORT}{RTSP_PATH}"

    async def stream_urls(self) -> StreamUrls:
        main = self.config.get(CONF_RTSP_URL) or self.default_rtsp_url()
        # 2. akışın yolu kılavuzda yok; kullanıcı girerse kullanılır
        return StreamUrls(main=main, sub=self.config.get(CONF_RTSP_SUB_URL) or None)

    async def probe(self) -> IntercomInfo:
        status, body = await self._http("GET", f"http://{self.host}/")
        if status >= 500:
            raise CannotConnect(f"Web arayüzü hata döndü ({status})")
        self.fingerprint_found = bool(_FINGERPRINT.search(body))
        # TODO(HAR): giriş isteği burada yapılacak; hatalı şifrede InvalidAuth.
        # TODO(HAR): model, MAC ve firmware General > Information sayfasından okunacak.
        # Parmak izi bulunamazsa şimdilik reddetmiyoruz: giriş sayfasında marka
        # adı geçmeyebilir. Otomatik algılama (0.5) bunu kesinleştirecek.
        # RTSP portunu kontrol etmiyoruz: Video Stream kapalıysa kurulum yine
        # tamamlanmalı; kamera görüntüsü gelmezse kullanıcı ayarı açar.
        self.info = IntercomInfo(brand=self.BRAND, model="C112")
        return self.info

    async def ping(self) -> bool:
        return await self._tcp_reachable(self.host, 80)

    def unlock_url(self, relay: int = 1) -> str:
        """DNAKE CGI kapı açma adresi. Şifre MD5 özeti olarak gönderilir."""
        user = self.config.get(CONF_USERNAME) or DEFAULT_USERNAME
        password = self.config.get(CONF_PASSWORD) or ""
        digest = hashlib.md5(password.encode()).hexdigest().upper()
        return (
            f"http://{self.host}/cgi-bin/webapi.cgi?api=unlock&index={relay - 1}"
            f"&username={quote(user, safe='')}&password={digest}"
        )

    async def unlock(self, relay: int = 1) -> None:
        if self.config.get(CONF_UNLOCK_URL):
            # Kullanıcı kendi adresini girdiyse onu kullan
            await super().unlock(relay)
            return
        if relay < 1:
            raise ValueError("Röle numarası 1'den başlar")
        # Kimlik bilgisi adreste; Basic Auth başlığı gönderilmez
        status, body = await self._http("GET", self.unlock_url(relay), auth=False)
        text = body.strip()
        if status in (401, 403) or text in ("401", "403"):
            raise InvalidAuth("Kapı açma reddedildi: kullanıcı adı ya da şifre hatalı")
        if status >= 400:
            raise CannotConnect(
                f"Kapı açma isteği başarısız ({status}). Cihazda Access > Access "
                "Control > Open Relay via HTTP açık mı?"
            )
        if "200" not in text:
            raise CannotConnect(
                f"Cihaz beklenmeyen yanıt verdi: {text[:80]!r}. Open Relay via HTTP "
                "açık mı?"
            )
