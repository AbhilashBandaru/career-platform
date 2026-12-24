"""Real database search; the embedding, rerank and language models are test doubles."""
import json
import re
import uuid
import zlib

import pytest

from app import worker
from app.ai import embeddings
from app.ai.ollama import OllamaClient
from app.ai.structured import AIError
from app.core.config import get_settings
from app.documents import chunking, search

BASE = "/api/v1/collections"
LEAVE = b"Employees receive 24 days of paid leave every year."
FOOD = b"The office canteen serves lunch from noon."


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def vector(text):
    """A crude stand-in: texts sharing words get similar vectors."""
    values = [0.0] * 384
    values[0] = 0.01
    for word in words(text):
        values[zlib.crc32(word.encode()) % 384] += 1
    return values


@pytest.fixture
def models(monkeypatch):
    reply = {"found": True, "answer": "24 days.", "sources": [1]}
    prompts = []

    def chat(self, model, prompt, schema=None, **kwargs):
        prompts.append(prompt)
        return {"message": {"content": json.dumps(reply)}}

    monkeypatch.setattr(OllamaClient, "chat", chat)
    monkeypatch.setattr(embeddings, "embed_passages", lambda texts: [vector(t) for t in texts])
    monkeypatch.setattr(embeddings, "embed_query", vector)
    monkeypatch.setattr(embeddings, "rerank",
                        lambda q, ps: [len(words(q) & words(p)) - 10.0 * (not words(q) & words(p)) for p in ps])
    return reply, prompts


def signed_in(make_client, email="asha@example.com"):
    client = make_client()
    response = client.post("/api/v1/auth/register", json={"email": email, "password": "correct-horse-battery"})
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return client


def run_all():
    while worker.run_once():
        pass


def upload(client, name, data):
    file = client.post("/api/v1/files", files={"file": (name, data)}).json()
    run_all()
    return file["id"]


def collection(client, *files):
    cid = client.post(BASE, json={"name": "Policies"}).json()["id"]
    for name, data in files:
        client.post(f"{BASE}/{cid}/documents", json={"file_id": upload(client, name, data)})
    run_all()
    return f"{BASE}/{cid}"


def ask(client, url, question):
    assert client.post(f"{url}/questions", json={"question": question}).status_code == 202
    run_all()
    return client.get(url).json()["messages"][0]


def test_answer_cites_the_retrieved_passage(make_client, models):
    client = signed_in(make_client)
    url = collection(client, ("leave.txt", LEAVE), ("food.txt", FOOD))
    message = ask(client, url, "How many days of paid leave?")
    assert message["answer"] == "24 days." and message["status"] == "succeeded"
    assert message["citations"][0]["file"] == "leave.txt"
    assert message["citations"][0]["page"] == 1 and "24 days" in message["citations"][0]["excerpt"]
    assert client.get("/api/v1/auth/export").json()["collections"][0]["name"] == "Policies"


@pytest.mark.parametrize("change", [
    {"found": False}, {"sources": []}, {"sources": [99]}, {"answer": "  "},
])
def test_unsupported_answers_are_not_shown(make_client, models, change):
    models[0].update(change)
    client = signed_in(make_client)
    message = ask(client, collection(client, ("leave.txt", LEAVE)), "How many days of paid leave?")
    assert message["answer"].startswith("I could not find") and message["citations"] == []


def test_weak_evidence_does_not_call_the_model(make_client, models, monkeypatch):
    monkeypatch.setattr(get_settings(), "min_rerank_score", -8.0)
    client = signed_in(make_client)
    url = collection(client, ("leave.txt", LEAVE))
    assert ask(client, url, "zebra giraffe volcano")["answer"].startswith("I could not find")
    assert models[1] == []


def test_deleting_removes_search_data_and_answers(make_client, models):
    client = signed_in(make_client)
    url = collection(client, ("leave.txt", LEAVE))
    ask(client, url, "How many days of paid leave?")
    document = client.get(url).json()["documents"][0]
    assert client.delete(f"{url}/documents/{document['id']}").status_code == 204
    assert client.get(url).json()["messages"] == []
    assert client.post(f"{url}/questions", json={"question": "Leave days?"}).status_code == 409

    client.post(f"{url}/documents", json={"file_id": document["file_id"]})
    run_all()
    ask(client, url, "How many days of paid leave?")
    client.delete(f"/api/v1/files/{document['file_id']}")  # deleting the file does the same
    result = client.get(url).json()
    assert result["documents"] == [] and result["messages"] == []
    assert client.delete(url).status_code == 204


def test_invalid_requests(make_client, models):
    client = signed_in(make_client)
    for body in ({}, {"name": "  "}, {"name": "x" * 101}, {"name": 5}):
        assert client.post(BASE, json=body).status_code == 422
    url = collection(client)
    assert client.post(f"{url}/documents", json={"file_id": str(uuid.uuid4())}).status_code == 404
    assert client.post(f"{url}/documents", json={"file_id": "x"}).status_code == 422
    for question in ("ab", "x" * 501, 7):
        assert client.post(f"{url}/questions", json={"question": question}).status_code == 422
    file_id = upload(client, "leave.txt", LEAVE)
    assert client.post(f"{url}/documents", json={"file_id": file_id}).status_code == 201
    assert client.post(f"{url}/documents", json={"file_id": file_id}).status_code == 409
    assert client.get(f"{BASE}/{uuid.uuid4()}").status_code == 404


def test_other_users_get_nothing(make_client, models):
    asha, ravi = signed_in(make_client), signed_in(make_client, "ravi@example.com")
    url = collection(asha, ("leave.txt", LEAVE))
    view = asha.get(url).json()
    document = view["documents"][0]
    for response in (
        ravi.get(url), ravi.delete(url), ravi.post(f"{url}/questions", json={"question": "Leave days?"}),
        ravi.post(f"{url}/documents", json={"file_id": document["file_id"]}),
        ravi.delete(f"{url}/documents/{document['id']}"), ravi.post(f"{url}/documents/{document['id']}/retry"),
    ):
        assert response.status_code == 404
    own = collection(ravi, ("food.txt", FOOD))
    assert ravi.post(f"{own}/documents", json={"file_id": document["file_id"]}).status_code == 404
    message = ask(ravi, own, "paid leave days office")
    assert all(c["file"] == "food.txt" for c in message["citations"])  # never Asha's text


def test_missing_search_model_can_be_retried(make_client, models, monkeypatch):
    def broken(texts):
        raise AIError("The search models could not be loaded.")

    working = embeddings.embed_passages
    monkeypatch.setattr(embeddings, "embed_passages", broken)
    client = signed_in(make_client)
    url = collection(client, ("leave.txt", LEAVE))
    document = client.get(url).json()["documents"][0]
    assert document["status"] == "failed" and "search models" in document["error"]
    monkeypatch.setattr(embeddings, "embed_passages", working)
    assert client.post(f"{url}/documents/{document['id']}/retry").status_code == 200
    run_all()
    assert client.get(url).json()["documents"][0]["status"] == "succeeded"
    assert client.post(f"{url}/documents/{document['id']}/retry").status_code == 409


def test_chunks_overlap_keep_pages_and_lose_nothing():
    page = " ".join(f"w{i}" for i in range(500))
    chunks = chunking.split([page, "second page", ""])
    assert [p for p, _ in chunks] == [1, 1, 1, 2]
    assert set(" ".join(t for p, t in chunks if p == 1).split()) == set(page.split())
    assert chunks[0][1].split()[-40:] == chunks[1][1].split()[:40]
    long = chunking.split(["x" * 4000])
    assert "".join(t for _, t in long) == "x" * 4000 and all(len(t) <= 1600 for _, t in long)


def test_rank_fusion_prefers_items_in_both_lists():
    assert search.merge(["a", "b"], ["b", "c"])[0] == "b"
