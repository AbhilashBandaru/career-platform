"""Helpers for tests that need a reviewed job and resume."""
from app import worker

JOB = {"title": "Backend Developer", "company": "Example Labs", "required_skills": ["Python"],
       "preferred_skills": [], "min_years": 0, "responsibilities": []}
RESUME = {"name": "Asha", "email": "a@example.com", "phone": "", "links": [], "summary": "",
          "skills": ["Python"], "education": [], "experience": [], "certifications": [],
          "projects": [{"name": "API", "technologies": [], "bullets": ["Built a Python service"]}]}


def signed_in(make_client, email="asha@example.com"):
    client = make_client()
    response = client.post("/api/v1/auth/register", json={"email": email, "password": "correct-horse-battery"})
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return client


def run_all():
    while worker.run_once():
        pass


def confirmed_job_and_resume(client):
    """Needs a model double that answers the <job> and <resume> prompts."""
    file = client.post("/api/v1/files", files={"file": ("cv.txt", b"Asha Python")}).json()
    run_all()
    version = client.post("/api/v1/resumes", json={"file_id": file["id"]}).json()["id"]
    job = client.post("/api/v1/jobs", json={"text": "Backend developer needed. " * 4}).json()["id"]
    run_all()
    client.put(f"/api/v1/resumes/versions/{version}", json=RESUME)
    client.put(f"/api/v1/jobs/{job}", json=JOB)
    return job, version
