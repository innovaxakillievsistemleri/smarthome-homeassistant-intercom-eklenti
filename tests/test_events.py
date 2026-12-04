"""Olay adresi üretme ve gelen isteği çözme testleri."""

from __future__ import annotations

from custom_components.innovax_intercom.events import build_event_url, parse_event

KNOWN = frozenset({"ring", "relay1_open", "motion"})


def test_build_event_url():
    url = build_event_url("http://192.168.1.10/", "/api/webhook/abc123", "ring")
    assert url == "http://192.168.1.10/api/webhook/abc123?event=ring"


def test_parse_from_query():
    assert parse_event({"event": "ring"}, None, KNOWN) == "ring"
    assert parse_event({"event": " RING "}, None, KNOWN) == "ring"


def test_parse_unknown_returns_none():
    assert parse_event({"event": "explode"}, None, KNOWN) is None
    assert parse_event({}, None, KNOWN) is None


def test_parse_from_json_body():
    assert parse_event({}, b'{"event": "motion"}', KNOWN) == "motion"


def test_parse_from_form_body():
    assert parse_event({}, "a=1&event=relay1_open", KNOWN) == "relay1_open"


def test_query_takes_priority_over_body():
    assert parse_event({"event": "ring"}, b'{"event": "motion"}', KNOWN) == "ring"


def test_bad_json_body_is_ignored():
    assert parse_event({}, b"{not json", KNOWN) is None
