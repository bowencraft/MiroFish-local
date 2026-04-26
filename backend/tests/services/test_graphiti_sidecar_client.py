from __future__ import annotations

import json
from urllib.error import URLError

import pytest

from app.services.graphiti_runtime.sidecar_client import GraphitiSidecarClient


class _FakeResponse:
    def __init__(self, payload: dict[str, object]):
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_graphiti_sidecar_client_calls_health_endpoint(monkeypatch):
    captured = {}

    def _fake_urlopen(request, timeout=0):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        return _FakeResponse({"ok": True, "mode": "sidecar"})

    monkeypatch.setattr("app.services.graphiti_runtime.sidecar_client.urlopen", _fake_urlopen)
    client = GraphitiSidecarClient(base_url="http://127.0.0.1:8899", timeout_seconds=4)

    result = client.healthcheck()

    assert result["ok"] is True
    assert captured["url"].endswith("/health")
    assert captured["timeout"] == 4


def test_graphiti_sidecar_client_surfaces_transport_errors(monkeypatch):
    def _fake_urlopen(request, timeout=0):
        raise URLError("boom")

    monkeypatch.setattr("app.services.graphiti_runtime.sidecar_client.urlopen", _fake_urlopen)
    client = GraphitiSidecarClient(base_url="http://127.0.0.1:8899", timeout_seconds=2)

    with pytest.raises(RuntimeError, match="Graphiti sidecar request failed"):
        client.invoke("health", {})

