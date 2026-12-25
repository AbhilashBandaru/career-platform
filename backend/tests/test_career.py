"""The AI model is replaced by a fixed test double; everything else is real."""
import json
import uuid
from datetime import date, timedelta

import pytest

from app.ai.ollama import OllamaClient, OllamaError
from app.career import coach, planner
from app.career.schemas import Projects
from tests_shared import JOB, RESUME, confirmed_job_and_resume, run_all, signed_in

BASE = "/api/v1/career"
GOAL = {"target_role": "Backend Developer", "hours_per_week": 10,
        "deadline": str(date.today() + timedelta(weeks=12)), "extra_skills": ["Kubernetes"]}


@pytest.fixture
def model(monkeypatch):
    def chat(self, model, prompt, schema=None, **kwargs):
        if "practice project" in prompt:
            skills = prompt.split("Skills: ")[1].split("\n")[0].split(", ")
            reply = {"projects": [{"skill": s, "tasks": ["Do one thing", "Do another"]} for s in skills]}
        else:
            reply = JOB if "<job>" in prompt else RESUME
        return {"message": {"content": json.dumps(reply)}}

    monkeypatch.setattr(OllamaClient, "chat", chat)


def test_prerequisites_come_first_and_time_is_respected():
    gaps = {"kubernetes": {"demand": 2, "partial": False, "reason": "r"}}
    items = planner.order(gaps, known=set())
    assert [i["skill"] for i in items] == ["linux", "docker", "kubernetes"]
    assert [i["skill"] for i in planner.order(gaps, {"linux", "docker"})] == ["kubernetes"]
    today = date(2026, 1, 1)
    planned = planner.schedule(items, 10, today + timedelta(weeks=4), today)
    assert [i["week"] for i in planned] == [2, 4, None]  # 20 h, 36 h, 66 h against 40 h
    partial = planner.order({"django": {"demand": 1, "partial": True, "reason": "r"}}, {"python"})
    assert partial[0]["hours"] == 15


def test_drafts_are_checked_and_revised(monkeypatch):
    drafts = [
        {"projects": [{"skill": "Docker", "tasks": ["See https://x.test", "b"]}]},
        {"projects": [{"skill": "docker", "tasks": ["a", "b"]}]},
    ]
    prompts = []

    def fake(prompt, shape):
        prompts.append(prompt)
        return Projects(**drafts[min(len(prompts) - 1, 1)])

    monkeypatch.setattr(coach, "generate", fake)
    assert coach.practice_tasks("Dev", [], ["docker"]) == {"docker": ["a", "b"]}
    assert "web link" in prompts[1]
    prompts.clear()
    assert coach.practice_tasks("Dev", [], ["kafka"]) == {} and len(prompts) == coach.MAX_DRAFTS


def test_goal_flow_progress_and_replan(make_client, model):
    client = signed_in(make_client)
    created = client.post(f"{BASE}/goals", json=GOAL)
    assert created.status_code == 201
    url = f"{BASE}/goals/{created.json()['id']}"
    run_all()
    goal = client.get(url).json()
    assert [i["skill"] for i in goal["items"]] == ["linux", "docker", "kubernetes"]
    assert all(i["tailored"] and i["url"].startswith("https://") for i in goal["items"])
    first = goal["items"][0]["id"]
    done = client.post(f"{url}/items/{first}", json={"done": True}).json()
    assert done["progress"] == 30 and done["hours_left"] == 46
    again = client.post(f"{url}/replan", json=GOAL | {"extra_skills": ["Kubernetes", "Git"]}).json()
    assert again["items"][0]["id"] == first and again["items"][0]["done"]
    assert {i["skill"] for i in again["items"]} == {"linux", "docker", "kubernetes", "git"}
    assert client.get("/api/v1/auth/export").json()["goals"][0]["target_role"] == "Backend Developer"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


def test_gaps_come_from_matched_jobs(make_client, model):
    client = signed_in(make_client)
    job, version = confirmed_job_and_resume(client)
    client.put(f"/api/v1/jobs/{job}", json=JOB | {"required_skills": ["Python", "Docker"]})
    client.post(f"/api/v1/jobs/{job}/match", json={"version_id": version})
    board = client.get(f"{BASE}/dashboard").json()
    assert board["profile"]["have"] == ["python"]
    assert [g["skill"] for g in board["profile"]["gaps"]] == ["docker"]
    assert board["best_match"] is not None and board["jobs"] == {"saved": 1} and board["files"] == 1
    goal = client.post(f"{BASE}/goals", json=GOAL | {"extra_skills": []}).json()
    assert goal["items"][-1]["reason"] == "Wanted by 1 of your matched jobs"


@pytest.mark.parametrize("change", [
    {"target_role": " "}, {"hours_per_week": 0}, {"hours_per_week": 61}, {"deadline": "soon"},
    {"deadline": str(date.today())}, {"deadline": str(date.today() + timedelta(days=800))},
    {"extra_skills": ["x" * 51]}, {"extra_skills": "python"},
])
def test_invalid_goals(make_client, change):
    assert signed_in(make_client).post(f"{BASE}/goals", json=GOAL | change).status_code == 422


def test_no_gaps_ownership_and_missing_items(make_client, model):
    asha, ravi = signed_in(make_client), signed_in(make_client, "ravi@example.com")
    assert asha.post(f"{BASE}/goals", json=GOAL | {"extra_skills": []}).status_code == 409
    url = f"{BASE}/goals/{asha.post(f'{BASE}/goals', json=GOAL).json()['id']}"
    item = asha.get(url).json()["items"][0]["id"]
    for response in (ravi.get(url), ravi.delete(url), ravi.post(f"{url}/replan", json=GOAL),
                     ravi.post(f"{url}/items/{item}", json={"done": True})):
        assert response.status_code == 404
    assert asha.post(f"{url}/items/{uuid.uuid4()}", json={"done": True}).status_code == 404
    assert ravi.get(f"{BASE}/goals").json() == []


def test_plan_exists_even_when_the_ai_is_off(make_client, monkeypatch):
    def off(self, *args, **kwargs):
        raise OllamaError("off")

    monkeypatch.setattr(OllamaClient, "chat", off)
    client = signed_in(make_client)
    url = f"{BASE}/goals/{client.post(f'{BASE}/goals', json=GOAL).json()['id']}"
    run_all()
    goal = client.get(url).json()
    assert len(goal["items"]) == 3 and goal["planning"]["status"] == "failed"
    assert goal["items"][0]["tasks"] and not goal["items"][0]["tailored"]
