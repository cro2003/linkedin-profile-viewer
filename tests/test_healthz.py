"""A deploy is judged by the status code of /healthz, so a dead database must fail it."""

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app import main


async def _up(*_):
    return True


async def _down(*_):
    raise ConnectionError


def _status(monkeypatch, mongo, redis):
    monkeypatch.setattr(main, "mongo", SimpleNamespace(admin=SimpleNamespace(command=mongo)))
    monkeypatch.setattr(main, "redis", SimpleNamespace(ping=redis))
    return TestClient(main.app).get("/healthz").status_code


def test_healthz_follows_its_databases(monkeypatch):
    assert _status(monkeypatch, _up, _up) == 200
    assert _status(monkeypatch, _down, _up) == 503
    assert _status(monkeypatch, _up, _down) == 503
