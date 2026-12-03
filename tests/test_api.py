import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from ragkit.rag import Answer
from ragkit.store import Hit


class StubPipeline:
    def retrieve(self, question, k, mode):
        return [Hit(text="texte", source="doc.md", score=0.9, payload={})][:k]

    def answer(self, question, k=4, mode="hybrid"):
        return Answer(question=question, answer="ok [1]",
                      sources=[{"rank": 1, "source": "doc.md", "score": 0.9, "text": "texte"}])


@pytest.fixture
def client(settings, monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    app.state.settings = settings
    app.state.pipeline = StubPipeline()
    with TestClient(app) as c:
        yield c
    del app.state.pipeline


def test_health_reports_memory(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert "rss_mb" in body["memory"]


def test_ask_and_search(client):
    assert client.post("/ask", json={"query": "q"}).json()["answer"] == "ok [1]"
    assert client.post("/search", json={"query": "q", "k": 1}).json()["hits"][0]["source"] == "doc.md"


def test_validation_rejects_bad_input(client):
    assert client.post("/ask", json={"query": ""}).status_code == 422
    assert client.post("/ask", json={"query": "q", "mode": "magic"}).status_code == 422


def test_api_key_guard(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "secret-for-tests")
    assert client.post("/ask", json={"query": "q"}).status_code == 401
    ok = client.post("/ask", json={"query": "q"}, headers={"X-API-Key": "secret-for-tests"})
    assert ok.status_code == 200
