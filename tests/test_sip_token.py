"""SIP köprüsü anahtar testleri."""

from __future__ import annotations

import pytest

from custom_components.innovax_intercom.sip_token import make_token, new_secret, verify_token


def test_roundtrip():
    secret = new_secret()
    token = make_token(secret, "eb246d11ec2f4cf9b793d6cf262d9600")
    assert verify_token(secret, token) == "eb246d11ec2f4cf9b793d6cf262d9600"


def test_token_is_stable_for_same_secret():
    # HA yeniden başladığında sır diskten okunur; aynı sır aynı anahtarı verir
    secret = new_secret()
    assert make_token(secret, "u1") == make_token(secret, "u1")


def test_rotated_secret_rejects_old_token():
    token = make_token(new_secret(), "u1")
    assert verify_token(new_secret(), token) is None


def test_token_bound_to_user():
    secret = new_secret()
    sig = make_token(secret, "u1").split(".", 1)[1]
    assert verify_token(secret, f"u2.{sig}") is None


@pytest.mark.parametrize("bad", [None, "", "u1", "u1.", ".abc", "a.b.c", "u1.AAAA"])
def test_malformed_tokens(bad):
    assert verify_token(new_secret(), bad) is None


def test_rejects_dotted_user_id():
    with pytest.raises(ValueError):
        make_token(new_secret(), "a.b")
