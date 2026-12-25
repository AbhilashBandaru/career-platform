"""The AI model is replaced by a fixed test double; everything else is real."""
import json
import uuid

import pytest

from app import worker
from app.ai.ollama import OllamaClient, OllamaError
from app.interview import coach
from tests_shared import JOB, RESUME, confirmed_job_and_resume, run_all, signed_in

BASE = "/api/v1/interviews"
FEEDBACK = {"quote": "used a queue", "strengths": "Clear.", "improvements": "Add numbers.",
            "relevance": 4, "correctness": 3, "structure": 4, "specificity": 2, "follow_up": "", "strong_answer": "Name the tool and the trade-off."}
LIST = {"questions": [{"category": "technical", "text": f"Question {n}?"} for n in range(1, 6)]}


@pytest.fixture
def model(monkeypatch):
    replies = {"feedback": dict(FEEDBACK), "list": LIST}

    def chat(self, model, prompt, schema=None, **kwargs):
        for marker, reply in (("<material>", replies["list"]), ("<answer>", replies["feedback"]),
                              ("<job>", JOB), ("<resume>", RESUME)):
            if marker in prompt:
                return {"message": {"content": json.dumps(reply)}}
        raise AssertionError("unexpected prompt")

    monkeypatch.setattr(OllamaClient, "chat", chat)
    return replies


def start(client, **extra):
    job, version = confirmed_job_and_resume(client)
    created = client.post(BASE, json={"job_id": job, "version_id": version, **extra})
    assert created.status_code == 201 and created.json()["status"] == "preparing"
    run_all()
    return f"{BASE}/{created.json()['id']}"


def reply(client, url, text="I used a queue for slow work."):
    current = client.get(url).json()["current_question_id"]
    response = client.post(f"{url}/questions/{current}/answer", json={"answer": text})
    assert response.status_code == 202
    run_all()
    return client.get(url).json()


def test_full_interview_can_be_resumed_and_reported(make_client, model):
    client = signed_in(make_client)
    url = start(client)
    first = client.get(url).json()
    assert first["status"] == "active" and len(first["questions"]) == 1  # later ones hidden
    state = reply(client, url)
    assert state["questions"][0]["feedback"]["quote"] == "used a queue"
    again = make_client()
    again.post("/api/v1/auth/login", json={"email": "asha@example.com", "password": "correct-horse-battery"})
    assert again.get(url).json()["current_question_id"] == state["current_question_id"]
    for _ in range(4):
        state = reply(client, url)
    assert state["status"] == "completed" and state["current_question_id"] is None
    assert state["report"] == {"answered": 5, "overall": 3.2, "focus_on": "specificity",
                               "averages": {"relevance": 4, "correctness": 3, "structure": 4, "specificity": 2}}
    assert client.get(BASE).json()[0]["overall"] == 3.2
    assert client.get("/api/v1/auth/export").json()["interviews"][0]["report"]["answered"] == 5
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


def test_follow_ups_are_limited(make_client, model):
    model["feedback"]["follow_up"] = "Can you say more?"
    client = signed_in(make_client)
    url = start(client)
    state = reply(client, url)
    assert state["questions"][-1]["follow_up"] is False or len(state["questions"]) == 2
    for _ in range(20):
        if state["status"] == "completed":
            break
        state = reply(client, url)
    assert len(state["questions"]) == 5 + 3
    follow = [q["follow_up"] for q in state["questions"]]
    assert sum(follow) == 3 and not any(a and b for a, b in zip(follow, follow[1:]))


def test_wrong_question_blank_and_long_answers(make_client, model):
    client = signed_in(make_client)
    url = start(client)
    current = client.get(url).json()["current_question_id"]
    for body in ({}, {"answer": "  "}, {"answer": "x" * 4001}, {"answer": 5}):
        assert client.post(f"{url}/questions/{current}/answer", json=body).status_code == 422
    assert client.post(f"{url}/questions/{uuid.uuid4()}/answer", json={"answer": "x"}).status_code == 404
    reply(client, url)
    assert client.post(f"{url}/questions/{current}/answer", json={"answer": "x"}).status_code == 409
    assert client.post(f"{url}/retry").status_code == 409
    done = client.post(f"{url}/finish").json()
    assert done["status"] == "completed" and done["report"]["answered"] == 1
    assert client.post(f"{url}/finish").status_code == 409


def test_creation_errors(make_client, model):
    client = signed_in(make_client)
    job, version = confirmed_job_and_resume(client)
    none = str(uuid.uuid4())
    assert client.post(BASE, json={}).status_code == 422
    assert client.post(BASE, json={"job_id": job, "version_id": version, "kind": "x"}).status_code == 422
    assert client.post(BASE, json={"job_id": none, "version_id": version}).status_code == 404
    assert client.post(BASE, json={"job_id": job, "version_id": none}).status_code == 404


def test_other_users_get_404(make_client, model):
    asha, ravi = signed_in(make_client), signed_in(make_client, "ravi@example.com")
    url = start(asha)
    current = asha.get(url).json()["current_question_id"]
    job, version = confirmed_job_and_resume(ravi)
    for response in (ravi.get(url), ravi.delete(url), ravi.post(f"{url}/finish"), ravi.post(f"{url}/retry"),
                     ravi.post(f"{url}/questions/{current}/answer", json={"answer": "x"})):
        assert response.status_code == 404
    assert ravi.get(BASE).json() == []


def test_ai_failures_keep_the_answer_and_can_be_retried(make_client, model, monkeypatch):
    client = signed_in(make_client)
    job, version = confirmed_job_and_resume(client)
    working = OllamaClient.chat

    def off(self, *args, **kwargs):
        raise OllamaError("off")

    monkeypatch.setattr(OllamaClient, "chat", off)
    url = f"{BASE}/{client.post(BASE, json={'job_id': job, 'version_id': version}).json()['id']}"
    run_all()
    assert client.get(url).json()["status"] == "failed"
    monkeypatch.setattr(OllamaClient, "chat", working)
    client.post(f"{url}/retry")
    run_all()
    monkeypatch.setattr(OllamaClient, "chat", off)
    state = reply(client, url, "My answer")
    assert "Ollama" in state["error"] and state["questions"][0]["answer"] == "My answer"
    monkeypatch.setattr(OllamaClient, "chat", working)
    assert client.post(f"{url}/retry").json()["waiting"] is True
    run_all()
    assert client.get(url).json()["questions"][0]["feedback"]["relevance"] == 4


def test_invented_quotes_are_removed_and_weak_output_rejected(monkeypatch):
    class Result:
        def __init__(self, data):
            self.data = data

        def model_dump(self):
            return dict(self.data)

    monkeypatch.setattr(coach, "generate", lambda *a: Result(FEEDBACK | {"quote": "never said"}))
    assert coach.assess("q", "short answer")["quote"] == ""
    assert coach.report([]) is None
