"""Sürücü katmanı testleri (Home Assistant gerektirmez)."""

from __future__ import annotations

import asyncio
import base64

import pytest

from custom_components.innovax_intercom.drivers import (
    CannotConnect,
    InvalidAuth,
    NotSupported,
    WrongBrand,
    brand_options,
    get_driver_class,
)
from custom_components.innovax_intercom.drivers.dnake import DnakeDriver
from custom_components.innovax_intercom.drivers.generic_sip import GenericSipDriver


# --- Sahte HTTP oturumu -----------------------------------------------------


class _Resp:
    def __init__(self, status: int, body: str) -> None:
        self.status = status
        self._body = body

    async def text(self, errors: str = "strict") -> str:
        return self._body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeSession:
    def __init__(self, status: int = 200, body: str = "") -> None:
        self.status = status
        self.body = body
        self.calls: list[tuple[str, str, dict]] = []

    def request(self, method, url, headers=None, **kwargs):
        self.calls.append((method, url, headers or {}))
        return _Resp(self.status, self.body)


# --- Sahte RTSP sunucusu (yalnızca TCP portu açık) --------------------------


async def _with_tcp_server(coro_factory):
    server = await asyncio.start_server(lambda r, w: w.close(), "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        return await coro_factory(port)
    finally:
        server.close()
        await server.wait_closed()


def run(coro):
    return asyncio.run(coro)


# --- Kayıt -----------------------------------------------------------------


def test_brand_list_has_dnake_first_and_generic():
    opts = brand_options()
    assert opts[0] == ("dnake", "DNAKE (deneysel)")
    assert ("generic_sip", "Genel SIP + RTSP") in opts


def test_unknown_brand_raises():
    with pytest.raises(WrongBrand):
        get_driver_class("yok_boyle_marka")


# --- Genel SIP + RTSP ------------------------------------------------------


def test_generic_probe_and_ping_with_open_rtsp_port():
    async def body(port):
        d = GenericSipDriver(
            config={"host": "127.0.0.1", "rtsp_url": f"rtsp://127.0.0.1:{port}/live"}
        )
        info = await d.probe()
        assert info.brand == "generic_sip"
        assert await d.ping() is True
        return d

    d = run(_with_tcp_server(body))
    # Sunucu kapandıktan sonra çevrimdışı görünmeli
    assert run(d.ping()) is False


def test_generic_probe_fails_when_rtsp_port_closed():
    async def body(port):
        return port

    closed_port = run(_with_tcp_server(body))  # sunucu artık kapalı
    d = GenericSipDriver(
        config={"host": "127.0.0.1", "rtsp_url": f"rtsp://127.0.0.1:{closed_port}/"}
    )
    with pytest.raises(CannotConnect):
        run(d.probe())


def test_generic_stream_urls():
    d = GenericSipDriver(
        config={"host": "h", "rtsp_url": "rtsp://h/main", "rtsp_sub_url": ""}
    )
    urls = run(d.stream_urls())
    assert urls.main == "rtsp://h/main"
    assert urls.sub is None


def test_generic_unlock_sends_request_with_basic_auth():
    s = FakeSession(200)
    d = GenericSipDriver(
        config={
            "host": "h",
            "unlock_url": "http://h/relay?n=1",
            "unlock_method": "post",
            "username": "admin",
            "password": "1234",
        },
        session=s,
    )
    run(d.unlock())
    method, url, headers = s.calls[0]
    assert method == "POST"
    assert url == "http://h/relay?n=1"
    assert headers["Authorization"] == "Basic " + base64.b64encode(b"admin:1234").decode()


@pytest.mark.parametrize("status,exc", [(401, InvalidAuth), (403, InvalidAuth), (500, CannotConnect)])
def test_generic_unlock_errors(status, exc):
    d = GenericSipDriver(
        config={"host": "h", "unlock_url": "http://h/r"}, session=FakeSession(status)
    )
    with pytest.raises(exc):
        run(d.unlock())


def test_generic_unlock_without_url_not_supported():
    d = GenericSipDriver(config={"host": "h"}, session=FakeSession())
    with pytest.raises(NotSupported):
        run(d.unlock())


def test_generic_capabilities_follow_config():
    d = GenericSipDriver(config={"host": "h"})
    assert d.capabilities.relay_count == 0
    assert d.capabilities.video is False
    d2 = GenericSipDriver(config={"host": "h", "rtsp_url": "rtsp://h/", "unlock_url": "http://h/"})
    assert d2.capabilities.relay_count == 1
    assert d2.capabilities.video is True


def test_unique_id_falls_back_to_brand_and_host():
    d = GenericSipDriver(config={"host": "192.168.1.50"})
    assert d.unique_id() == "generic_sip_192.168.1.50"


# --- DNAKE -----------------------------------------------------------------


def test_dnake_probe_detects_fingerprint():
    s = FakeSession(200, "<title>DNAKE Web</title>")
    d = DnakeDriver(config={"host": "10.0.0.5", "username": "admin", "password": "x"}, session=s)
    info = run(d.probe())
    assert info.brand == "dnake"
    assert info.model == "C112"
    assert d.fingerprint_found is True
    assert s.calls[0][1] == "http://10.0.0.5/"


def test_dnake_probe_server_error_is_cannot_connect():
    d = DnakeDriver(config={"host": "h", "username": "a", "password": "b"}, session=FakeSession(502))
    with pytest.raises(CannotConnect):
        run(d.probe())


def test_dnake_unlock_uses_manual_url_until_har():
    s = FakeSession(200)
    d = DnakeDriver(
        config={"host": "h", "username": "a", "password": "b", "unlock_url": "http://h/open"},
        session=s,
    )
    run(d.unlock())
    assert s.calls[-1][1] == "http://h/open"


def test_dnake_unlock_uses_cgi_command_with_md5_password():
    s = FakeSession(200, "200")
    d = DnakeDriver(
        config={"host": "192.168.3.119", "username": "admin", "password": "123456"},
        session=s,
    )
    run(d.unlock())
    method, url, headers = s.calls[-1]
    assert method == "GET"
    # DNAKE destek makalesindeki örnekle aynı (röle 1 -> index 0)
    assert url == (
        "http://192.168.3.119/cgi-bin/webapi.cgi?api=unlock&index=0"
        "&username=admin&password=E10ADC3949BA59ABBE56E057F20F883E"
    )
    assert "Authorization" not in headers


def test_dnake_unlock_relay_2_uses_index_1():
    d = DnakeDriver(config={"host": "h", "username": "admin", "password": "x"})
    assert "&index=1&" in d.unlock_url(2)


@pytest.mark.parametrize(
    "status,body,exc",
    [(200, "401", InvalidAuth), (401, "", InvalidAuth), (404, "", CannotConnect), (200, "error", CannotConnect)],
)
def test_dnake_unlock_errors(status, body, exc):
    d = DnakeDriver(
        config={"host": "h", "username": "admin", "password": "x"}, session=FakeSession(status, body)
    )
    with pytest.raises(exc):
        run(d.unlock())


def test_dnake_capabilities_ring_via_http_event():
    caps = DnakeDriver(config={"host": "h"}).capabilities
    assert caps.ring_source == "action_url"
    assert caps.two_way_audio is True
    assert caps.lock_state is True


def test_dnake_default_rtsp_url_from_manual_format():
    d = DnakeDriver(config={"host": "192.168.1.60", "username": "admin", "password": "123456"})
    urls = run(d.stream_urls())
    assert urls.main == "rtsp://admin:123456@192.168.1.60:8554/ch01"
    assert urls.sub is None


def test_dnake_rtsp_url_escapes_special_chars_and_override_wins():
    d = DnakeDriver(config={"host": "h", "username": "admin", "password": "p@ss:1"})
    assert run(d.stream_urls()).main == "rtsp://admin:p%40ss%3A1@h:8554/ch01"
    d2 = DnakeDriver(config={"host": "h", "username": "a", "password": "b", "rtsp_url": "rtsp://x/y"})
    assert run(d2.stream_urls()).main == "rtsp://x/y"


def test_dnake_events_match_manual_http_event_rows():
    ev = DnakeDriver.EVENTS
    assert ev["ring"] == "Push Call Button"
    assert ev["relay1_open"] == "Relay 1 Triggered"
    assert ev["relay1_closed"] == "Relay 1 Closed"
    assert len(ev) == 13


def test_dnake_username_defaults_to_admin():
    spec = next(f for f in DnakeDriver.FIELDS if f.key == "username")
    assert spec.default == "admin"
