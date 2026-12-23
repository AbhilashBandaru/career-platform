"""The AI model is replaced by a fixed test double; everything else is real."""
import json
import uuid

import pytest

from app import worker
from app.ai.ollama import OllamaClient, OllamaError
from app.jobs import skills
from app.jobs.matching import match
from app.jobs.schemas import JobData
from app.resume.schemas import ResumeData

JOBS = "/api/v1/jobs"
TEXT = ("Backend Developer at Example Labs. Required: Python, Postgres, Docker, Kafka. "
        "Nice to have: React JS. 2 years experience.")
JOB = {"title": "Backend Developer", "company": "Example Labs",
       "required_skills": ["Python", "Postgres", "Docker", "Kafka"],
       "preferred_skills": ["ReactJS"], "min_years": 2, "responsibilities": []}
RESUME = {"name": "Asha", "email": "a@example.com", "phone": "", "links": [], "summary": "",
          "skills": ["Python", "MySQL"], "education": [], "experience": [], "certifications": [],
          "projects": [{"name": "API", "technologies": ["Docker"],
                        "bullets": ["Built a Python service"]}]}


@pytest.fixture
def model(monkeypatch):
    def chat(self, model, prompt, schema=None, **kwargs):
        return {"message": {"content": json.dumps(JOB if "<job>" in prompt else RESUME)}}

    monkeypatch.setattr(OllamaClient, "chat", chat)


def signed_in(make_client, email="asha@example.com"):
    client = make_client()
    response = client.post("/api/v1/auth/register", json={"email": email, "password": "correct-horse-battery"})
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return client


def run_all():
    while worker.run_once():
        pass


def confirmed_resume(client):
    file = client.post("/api/v1/files", files={"file": ("cv.txt", b"Asha Python MySQL Docker")}).json()
    run_all()
    version = client.post("/api/v1/resumes", json={"file_id": file["id"]}).json()["id"]
    run_all()
    client.put(f"/api/v1/resumes/versions/{version}", json=RESUME)
    return version


def test_score_is_explainable_and_repeatable():
    result = match(JobData(**JOB), ResumeData(**RESUME), years=1)
    status = {s["skill"]: s["status"] for s in result["skills"]}
    assert status == {"Python": "matched", "Postgres": "partial", "Docker": "matched",
                      "Kafka": "missing", "ReactJS": "missing"}
    points = {p["part"]: p["points"] for p in result["parts"]}
    assert points == {"Required skills": 37.5, "Preferred skills": 0, "Experience": 7.5,
                      "Project evidence": 5.0}
    assert result["score"] == round(sum(points.values())) == 50
    assert result == match(JobData(**JOB), ResumeData(**RESUME), years=1)


def test_absent_parts_are_scaled_to_100():
    job = JobData(**JOB | {"required_skills": ["python"], "preferred_skills": [], "min_years": 0})
    result = match(job, ResumeData(**RESUME), years=0)
    assert result["score"] == 100 and sum(p["maximum"] for p in result["parts"]) == pytest.approx(100)


@pytest.mark.parametrize("sentence,name,found", [
    ("Used JavaScript daily", "java", False), ("Wrote Java code", "java", True),
    ("Deployed on k8s", "kubernetes", True), ("We go fast", "go", False),
    ("Grade C", "c", False), ("Built in C++", "c++", True),
])
def test_skill_mentions(sentence, name, found):
    assert skills.mentions(sentence, name) is found
    assert skills.canonical("  ReactJS. ") == "react"


def test_full_flow(make_client, model):
    client = signed_in(make_client)
    version = confirmed_resume(client)
    created = client.post(JOBS, json={"text": TEXT})
    assert created.status_code == 201
    url = f"{JOBS}/{created.json()['id']}"
    body = {"version_id": version, "years": 1}
    assert client.put(url, json=JOB).status_code == 409  # still being read
    assert client.post(f"{url}/match", json=body).status_code == 409
    run_all()
    assert client.get(url).json()["data"]["company"] == "Example Labs"
    assert client.put(url, json=JOB).json()["confirmed"] is True
    assert client.post(f"{url}/match", json=body).json()["matches"][0]["score"] == 50
    assert client.post(f"{url}/match", json=body).status_code == 200
    assert len(client.get(url).json()["matches"]) == 1
    assert client.get(JOBS).json()[0]["missing"] == ["Kafka", "ReactJS"]
    assert client.post(f"{url}/status", json={"status": "applied"}).json()["status"] == "applied"
    assert client.get("/api/v1/auth/export").json()["jobs"][0]["text"] == TEXT
    assert client.put(url, json=JOB | {"min_years": 3}).json()["matches"] == []
    empty = JOB | {"required_skills": [], "preferred_skills": []}
    client.put(url, json=empty)
    assert client.post(f"{url}/match", json=body).json()["error"]["code"] == "no_skills"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


@pytest.mark.parametrize("body", [
    {}, {"text": "too short"}, {"text": "x" * 12_001}, {"file_id": "abc"},
    {"text": TEXT, "file_id": str(uuid.uuid4())},
])
def test_invalid_job(make_client, body):
    assert signed_in(make_client).post(JOBS, json=body).status_code == 422


def test_invalid_updates_and_file_source(make_client, model):
    client = signed_in(make_client)
    assert client.post(JOBS, json={"file_id": str(uuid.uuid4())}).status_code == 404
    file = client.post("/api/v1/files", files={"file": ("job.txt", TEXT.encode())}).json()
    assert client.post(JOBS, json={"file_id": file["id"]}).status_code == 409
    run_all()
    url = f"{JOBS}/{client.post(JOBS, json={'file_id': file['id']}).json()['id']}"
    run_all()
    assert client.put(url, json=JOB | {"min_years": -1}).status_code == 422
    assert client.post(f"{url}/status", json={"status": "hired"}).status_code == 422
    assert client.post(f"{url}/match", json={"version_id": str(uuid.uuid4()), "years": 99}).status_code == 422
    assert client.post(f"{url}/retry").status_code == 409


def test_other_users_get_404(make_client, model):
    asha, ravi = signed_in(make_client), signed_in(make_client, "ravi@example.com")
    version = confirmed_resume(asha)
    url = f"{JOBS}/{asha.post(JOBS, json={'text': TEXT}).json()['id']}"
    run_all()
    asha.put(url, json=JOB)
    assert ravi.get(JOBS).json() == []
    for response in (ravi.get(url), ravi.put(url, json=JOB), ravi.delete(url), ravi.post(f"{url}/retry"),
                     ravi.post(f"{url}/status", json={"status": "offer"}),
                     ravi.post(f"{url}/match", json={"version_id": version})):
        assert response.status_code == 404
    own = f"{JOBS}/{ravi.post(JOBS, json={'text': TEXT}).json()['id']}"
    run_all()
    ravi.put(own, json=JOB)
    assert ravi.post(f"{own}/match", json={"version_id": version}).status_code == 404  # Asha's resume


def test_failed_reading_can_be_retried(make_client, monkeypatch):
    def off(self, *args, **kwargs):
        raise OllamaError("off")

    monkeypatch.setattr(OllamaClient, "chat", off)
    client = signed_in(make_client)
    url = f"{JOBS}/{client.post(JOBS, json={'text': TEXT}).json()['id']}"
    run_all()
    assert client.get(url).json()["extraction"]["status"] == "failed"
    assert client.post(f"{url}/retry").json()["extraction"]["status"] == "queued"
