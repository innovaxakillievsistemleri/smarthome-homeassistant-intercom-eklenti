"""Cihazdan gelen olaylar (Home Assistant'a bağımlı değil).

Kapı üniteleri zil, röle, giriş, kart gibi olaylarda HA'daki bir webhook
adresini çağırır. Hangi olayın geldiği adresin sonundaki `?event=...`
parametresinden okunur. Bu modül olay anahtarlarını, adres üretmeyi ve
gelen isteği çözmeyi içerir.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from urllib.parse import urlencode

# Ortak olay anahtarları (tüm markalarda aynı)
EV_RING = "ring"
EV_CALL_START = "call_start"
EV_HANG_UP = "hang_up"
EV_RELAY1_OPEN = "relay1_open"
EV_RELAY1_CLOSED = "relay1_closed"
EV_INPUT1_ON = "input1_on"
EV_INPUT1_OFF = "input1_off"
EV_INPUT2_ON = "input2_on"
EV_INPUT2_OFF = "input2_off"
EV_CARD_VALID = "card_valid"
EV_CARD_INVALID = "card_invalid"
EV_QR_CODE = "qr_code"
EV_MOTION = "motion"

# "Olaylar" entity'sinde görünen, durum tutmayan olaylar
MOMENTARY_EVENTS = (
    EV_CALL_START,
    EV_HANG_UP,
    EV_CARD_VALID,
    EV_CARD_INVALID,
    EV_QR_CODE,
    EV_MOTION,
)

# Açık/kapalı durumu olan olay çiftleri: anahtar -> (açık olayı, kapalı olayı)
STATE_PAIRS = {
    "relay1": (EV_RELAY1_OPEN, EV_RELAY1_CLOSED),
    "input1": (EV_INPUT1_ON, EV_INPUT1_OFF),
    "input2": (EV_INPUT2_ON, EV_INPUT2_OFF),
}

EVENT_PARAM = "event"


def build_event_url(base_url: str, webhook_path: str, event: str) -> str:
    """Cihaza yazılacak tam adres: http://ha/api/webhook/<id>?event=ring"""
    return f"{base_url.rstrip('/')}{webhook_path}?{urlencode({EVENT_PARAM: event})}"


def parse_event(
    query: Mapping[str, str], body: bytes | str | None, known: set[str] | frozenset[str]
) -> str | None:
    """İstekten olay anahtarını çıkarır; bilinmeyen olaylar için None döner.

    Öncelik adres parametresindedir. Bazı cihazlar parametreyi gövdede
    gönderebilir; o yüzden JSON ya da form gövdesine de bakılır.
    """
    candidates: list[str] = []
    if value := query.get(EVENT_PARAM):
        candidates.append(value)
    if body:
        text = body.decode(errors="replace") if isinstance(body, bytes) else body
        text = text.strip()
        if text.startswith("{"):
            try:
                data = json.loads(text)
            except ValueError:
                data = None
            if isinstance(data, dict) and isinstance(data.get(EVENT_PARAM), str):
                candidates.append(data[EVENT_PARAM])
        else:
            for part in text.split("&"):
                key, _, value = part.partition("=")
                if key.strip() == EVENT_PARAM and value:
                    candidates.append(value.strip())
    for candidate in candidates:
        key = candidate.strip().lower()
        if key in known:
            return key
    return None
