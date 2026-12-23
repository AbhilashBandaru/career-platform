"""The AI model is replaced by a fixed test double; everything else is real."""
import json
import uuid

import pytest

from app import worker
from app.ai.ollama import OllamaClient, OllamaError
from app.ai.structured import AIError, generate, inline_schema
from app.resume import ai, rules
from app.resume.schemas import ResumeData, Rewrites

RESUMES = "/api/v1/resumes"
SOURCE = """Asha Verma
asha@example.com | 9000000000 | github.com/asha
Skills: Python, SQL, Git, FastAPI, Docker
Education: Example College, B.Tech CSE, 2025
Projects: Library API
Built a library API with FastAPI
Was responsible for testing with 20 cases"""

DATA = {
    "name": "Asha Verma", "email": "asha@example.com", "phone": "9000000000",
    "links": ["github.com/asha"], "summary": "", "skills": ["Python", "SQL", "Git", "FastAPI", "Docker"],
    "education": [{"institution": "Example College", "degree": "B.Tech CSE", "years": "2025"}],
    "experience": [], "certifications": [],
    "projects": [{"name": "Library API", "technologies": ["FastAPI"],
                  "bullets": ["Built a library API with FastAPI", "Was responsible for testing with 20 cases"]}],
}
WEAK = "Was responsible for testing with 20 cases"


@pytest.fixture
def model(monkeypatch):
    """Answers like the model would. Change `replies` to change its behaviour."""
    replies = {"extract": DATA, "rewrite": {"rewrites": [
        {"number": 1, "text": "Tested with 20 cases"},
        {"number": 2, "text": "Built a FastAPI library API"},
        {"number": 99, "text": "ignored"}]}}

    def chat(self, model, prompt, schema=None, **kwargs):
        kind = "extract" if "<resume>" in prompt else "rewrite"
        return {"message": {"content": json.dumps(replies[kind])}}

    monkeypatch.setattr(OllamaClient, "chat", chat)
    return replies


def signed_in(make_client, email="asha@example.com"):
    client = make_client()
    response = client.post("/api/v1/auth/register", json={"email": email, "password": "correct-horse-battery"})
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return client


def run_all():
    while worker.run_once():
        pass


def new_resume(client):
    file = client.post("/api/v1/files", files={"file": ("cv.txt", SOURCE.encode())}).json()
    run_all()
    return file["id"], client.post(RESUMES, json={"file_id": file["id"]})


def test_full_flow(make_client, model):
    client = signed_in(make_client)
    _, created = new_resume(client)
    assert created.status_code == 201 and created.json()["extraction"]["status"] == "queued"
    url = f"{RESUMES}/versions/{created.json()['id']}"
    assert client.post(f"{url}/analyse").json()["error"]["code"] == "not_confirmed"
    run_all()
    version = client.get(url).json()
    assert version["data"]["name"] == "Asha Verma" and version["unverified"] == []

    assert client.put(url, json=DATA).json()["confirmed"] is True
    analysed = client.post(f"{url}/analyse").json()
    assert analysed["score"] == sum(r["points"] for r in analysed["rules"])
    assert client.post(f"{url}/apply").status_code == 409
    assert client.post(f"{url}/suggest").status_code == 202
    assert client.post(f"{url}/suggest").status_code == 409  # already queued
    run_all()
    suggestion = next(f for f in client.get(url).json()["findings"] if f["suggestion"])
    assert suggestion["evidence"] == WEAK
    decide = f"{RESUMES}/findings/{suggestion['id']}/decision"
    assert client.post(decide, json={"decision": "maybe"}).status_code == 422
    assert client.post(decide, json={"decision": "accepted"}).status_code == 200
    new = client.post(f"{url}/apply")
    assert new.status_code == 201 and new.json()["number"] == 2
    assert "Tested with 20 cases" in new.json()["data"]["projects"][0]["bullets"]
    assert client.get(url).json()["data"] == DATA  # history is unchanged
    assert [v["number"] for v in client.get(RESUMES).json()[0]["versions"]] == [2, 1]
    assert client.get("/api/v1/auth/export").json()["resumes"][0]["title"] == "cv.txt"


def test_editing_a_confirmed_version_makes_a_new_one(make_client, model):
    client = signed_in(make_client)
    url = f"{RESUMES}/versions/{new_resume(client)[1].json()['id']}"
    assert client.put(url, json=DATA).status_code == 409  # still being read
    run_all()
    client.put(url, json=DATA)
    assert client.put(url, json=DATA).json()["number"] == 1
    assert client.put(url, json=DATA | {"phone": "1"}).json()["number"] == 2
    assert client.put(url, json={"name": "x"}).status_code == 422
    assert client.put(url, json=DATA | {"summary": "x" * 70_000}).status_code == 413


def test_creation_errors_and_deletion(make_client, model):
    client = signed_in(make_client)
    assert client.post(RESUMES, json={}).status_code == 422
    assert client.post(RESUMES, json={"file_id": 5}).status_code == 422
    assert client.post(RESUMES, json={"file_id": str(uuid.uuid4())}).status_code == 404
    pending = client.post("/api/v1/files", files={"file": ("p.txt", b"pending")}).json()
    assert client.post(RESUMES, json={"file_id": pending["id"]}).status_code == 409
    file_id, created = new_resume(client)
    assert client.post(RESUMES, json={"file_id": file_id}).status_code == 409
    client.delete(f"/api/v1/files/{file_id}")  # removing the file removes its resume
    assert client.get(RESUMES).json() == []
    assert client.get(f"{RESUMES}/versions/{created.json()['id']}").status_code == 404
    _, again = new_resume(client)
    assert client.delete(f"{RESUMES}/{again.json()['resume_id']}").status_code == 204


def test_other_users_get_404(make_client, model):
    asha, ravi = signed_in(make_client), signed_in(make_client, "ravi@example.com")
    file_id, created = new_resume(asha)
    run_all()
    url = f"{RESUMES}/versions/{created.json()['id']}"
    asha.put(url, json=DATA)
    finding = asha.post(f"{url}/analyse").json()["findings"][0]["id"]
    assert ravi.get(RESUMES).json() == []
    for response in (
        ravi.post(RESUMES, json={"file_id": file_id}), ravi.get(url), ravi.put(url, json=DATA),
        ravi.post(f"{url}/analyse"), ravi.post(f"{url}/suggest"), ravi.post(f"{url}/apply"),
        ravi.post(f"{url}/retry"), ravi.delete(f"{RESUMES}/{created.json()['resume_id']}"),
        ravi.post(f"{RESUMES}/findings/{finding}/decision", json={"decision": "accepted"}),
    ):
        assert response.status_code == 404


def test_ai_failure_is_shown_and_can_be_retried(make_client, monkeypatch):
    def off(self, *args, **kwargs):
        raise OllamaError("off")

    monkeypatch.setattr(OllamaClient, "chat", off)
    client = signed_in(make_client)
    url = f"{RESUMES}/versions/{new_resume(client)[1].json()['id']}"
    run_all()
    assert "Ollama" in client.get(url).json()["extraction"]["error"]
    assert client.post(f"{url}/retry").json()["extraction"]["status"] == "queued"


def test_invented_values_are_flagged():
    data = ResumeData(**DATA | {"skills": ["Python", "Kubernetes"]})
    assert rules.unverified(data, SOURCE) == ["Kubernetes"]


@pytest.mark.parametrize("rewrite,ok", [
    ("Tested with 20 cases", True),
    ("Tested the FastAPI service with 20 cases", False),  # moved from another bullet
    ("Tested with 50 cases", False),   # new number
    ("Tested using Kubernetes, 20 cases", False),   # new technology
    ("", False), (WEAK, False),
])
def test_rewrites_may_not_add_facts(rewrite, ok):
    assert rules.is_faithful(WEAK, rewrite) is ok


def test_scoring_is_repeatable_and_handles_an_empty_resume():
    empty = ResumeData(**{k: ([] if isinstance(v, list) else "") for k, v in DATA.items()})
    assert rules.analyse(empty, "")["score"] == 0
    data = ResumeData(**DATA)
    assert rules.analyse(data, SOURCE) == rules.analyse(data, SOURCE)


class Scripted:
    def __init__(self, *contents, done_reason="stop"):
        self.contents, self.done_reason = list(contents), done_reason

    def chat(self, *args, **kwargs):
        return {"message": {"content": self.contents.pop(0)}, "done_reason": self.done_reason}


def test_structured_output_retries_once():
    assert generate("p", Rewrites, Scripted("oops", '{"rewrites": []}')).rewrites == []
    with pytest.raises(AIError, match="unusable"):
        generate("p", Rewrites, Scripted("a", "b"))
    with pytest.raises(AIError, match="cut off"):
        generate("p", Rewrites, Scripted("a", done_reason="length"))


def test_schema_has_no_references_and_long_input_is_refused():
    assert "$ref" not in json.dumps(inline_schema(ResumeData))
    with pytest.raises(AIError, match="too long"):
        ai.extract("x" * (ai.MAX_SOURCE + 1))
