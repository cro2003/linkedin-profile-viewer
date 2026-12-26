"""The visitor's address decides who gets the free quota: get it wrong and any caller
can dodge the limit by sending a header."""

from types import SimpleNamespace

import pytest

from app.auth import client_ip
from app.config import settings


def request(host="172.18.0.2", forwarded=None):
    headers = {"x-forwarded-for": forwarded} if forwarded is not None else {}
    return SimpleNamespace(client=SimpleNamespace(host=host), headers=headers)


@pytest.fixture
def behind(monkeypatch):
    def configure(count):
        monkeypatch.setattr(settings, "trust_proxy_headers", count > 0)
        monkeypatch.setattr(settings, "trusted_proxy_count", count or 1)

    return configure


def test_header_ignored_without_a_proxy(behind):
    behind(0)
    assert client_ip(request("203.0.113.9", "1.2.3.4")) == "203.0.113.9"


def test_visitor_behind_one_proxy(behind):
    behind(1)
    assert client_ip(request(forwarded="203.0.113.9")) == "203.0.113.9"


def test_visitor_behind_two_proxies(behind):
    behind(2)
    assert client_ip(request(forwarded="203.0.113.9, 10.0.0.1")) == "203.0.113.9"


def test_forged_entry_is_not_believed(behind):
    behind(2)
    assert client_ip(request(forwarded="1.2.3.4, 203.0.113.9, 10.0.0.1")) == "203.0.113.9"


@pytest.mark.parametrize("forwarded", [None, "", "10.0.0.1"])
def test_falls_back_to_peer_when_the_header_is_too_short(behind, forwarded):
    behind(2)
    assert client_ip(request(forwarded=forwarded)) == "172.18.0.2"


def test_missing_client_does_not_crash(behind):
    behind(0)
    assert client_ip(SimpleNamespace(client=None, headers={})) == "unknown"
