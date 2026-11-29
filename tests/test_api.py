"""API complete via TestClient, backend en memoire et modele factice."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("AGENTHUB_BACKEND", "memory")
    monkeypatch.setenv("AGENTHUB_LLM_MODE", "fake")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("MLFLOW_DISABLE_AGENT_HINT", "1")
    from agenthub.config import get_config, get_settings

    get_settings.cache_clear()
    get_config.cache_clear()
    from agenthub.main import create_app

    with TestClient(create_app()) as c:
        yield c


def _sse(text: str) -> list[dict]:
    events = []
    for block in re.split(r"\r?\n\r?\n", text.strip()):
        ev: dict = {}
        for line in block.splitlines():
            if line.startswith("event:"):
                ev["event"] = line.split(":", 1)[1].strip()
            if line.startswith("data:"):
                ev["data"] = json.loads(line.split(":", 1)[1].strip())
        if "event" in ev:
            events.append(ev)
    return events


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_profiles(client: TestClient) -> None:
    roles = {p["role"] for p in client.get("/v1/profiles").json()}
    assert roles == {"employe", "sav", "it_admin"}


def test_auth_requise(client: TestClient) -> None:
    r = client.post("/v1/chat", json={"conversation_id": "c", "message": "bonjour"})
    assert r.status_code in (401, 422)
    r2 = client.post(
        "/v1/chat",
        headers={"X-API-Key": "mauvaise"},
        json={"conversation_id": "c", "message": "bonjour"},
    )
    assert r2.status_code == 401


def test_chat_stream_rh(client: TestClient) -> None:
    r = client.post(
        "/v1/chat",
        headers={"X-API-Key": "demo-employe"},
        json={"conversation_id": "c1", "message": "combien de jours de teletravail"},
    )
    events = _sse(r.text)
    types = {e["event"] for e in events}
    assert {"route", "token", "done"} <= types
    done = next(e for e in events if e["event"] == "done")
    assert done["data"]["route"] == "rh"
    assert "latence_ms" in done["data"]


def test_approbation_cree_ticket(client: TestClient) -> None:
    h = {"X-API-Key": "demo-it"}
    r = client.post(
        "/v1/chat",
        headers=h,
        json={"conversation_id": "c2", "message": "mon imprimante est en panne"},
    )
    events = _sse(r.text)
    appr = next(e for e in events if e["event"] == "approval_required")
    assert appr["data"]["value"]["id"] == "c2"
    r2 = client.post("/v1/approvals/c2", headers=h, json={"approved": True, "priorite": "haute"})
    events2 = _sse(r2.text)
    tool = next(e for e in events2 if e["event"] == "tool")
    assert "TK-" in tool["data"]["value"]["resume"]


def test_limite_de_debit(client: TestClient) -> None:
    h = {"X-API-Key": "demo-employe"}
    # La configuration autorise 30 requetes par minute : on depasse volontairement.
    codes = set()
    for i in range(40):
        r = client.post(
            "/v1/chat", headers=h, json={"conversation_id": f"r{i}", "message": "bonjour"}
        )
        codes.add(r.status_code)
    assert 429 in codes
