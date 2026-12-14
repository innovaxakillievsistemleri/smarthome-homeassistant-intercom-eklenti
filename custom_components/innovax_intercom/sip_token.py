"""SIP köprüsü erişim anahtarları (Home Assistant içe aktarmaz; testler HA olmadan çalışır).

Anahtar, kullanıcı kimliğinin HMAC-SHA256 imzasıdır: ``<user_id>.<imza>``.
İmza sırrı diskte saklanır; bu yüzden anahtar Home Assistant yeniden başlasa
ya da güncellense de geçerli kalır. Sır yenilenirse (rotate) tüm anahtarlar
geçersiz olur ve tarayıcılar yeni anahtar alır.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

SECRET_BYTES = 32


def new_secret() -> str:
    """Yeni bir imza sırrı üretir (hex)."""
    return secrets.token_hex(SECRET_BYTES)


def _sign(secret: str, user_id: str) -> str:
    digest = hmac.new(
        bytes.fromhex(secret), user_id.encode("utf-8"), hashlib.sha256
    ).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def make_token(secret: str, user_id: str) -> str:
    """Kullanıcıya özel, süresiz erişim anahtarı."""
    if not user_id or "." in user_id:
        raise ValueError("geçersiz kullanıcı kimliği")
    return f"{user_id}.{_sign(secret, user_id)}"


def verify_token(secret: str, token: str | None) -> str | None:
    """Anahtar geçerliyse kullanıcı kimliğini, değilse None döndürür."""
    if not token or token.count(".") != 1:
        return None
    user_id, sig = token.split(".", 1)
    if not user_id or not sig:
        return None
    if hmac.compare_digest(sig, _sign(secret, user_id)):
        return user_id
    return None
