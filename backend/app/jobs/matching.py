"""Deterministic match score: the same inputs always give the same result."""
from app.jobs import skills
from app.jobs.schemas import JobData
from app.resume.schemas import ResumeData

VERSION = "1"
WEIGHTS = {"Required skills": 60, "Preferred skills": 15, "Experience": 15, "Project evidence": 10}


def _find(name: str, listed: set[str], lines: list[str]) -> str | None:
    """Evidence that the resume shows this skill, or None."""
    for line in lines:
        if skills.mentions(line, name):
            return line
    return "Listed under skills" if name in listed else None


def match(job: JobData, resume: ResumeData, years: float) -> dict:
    listed = {skills.canonical(s) for s in resume.skills}
    lines = [b for item in [*resume.experience, *resume.projects] for b in item.bullets]
    lines += [", ".join(p.technologies) for p in resume.projects if p.technologies]
    listed |= {skills.canonical(t) for p in resume.projects for t in p.technologies}

    results, seen = [], set()
    for kind, wanted in (("required", job.required_skills), ("preferred", job.preferred_skills)):
        for raw in wanted:
            name = skills.canonical(raw)
            if not name or name in seen:
                continue
            seen.add(name)
            evidence, status = _find(name, listed, lines), "matched"
            if evidence is None:
                status = "missing"
                for other in sorted(skills.related(name)):
                    if _find(other, listed, lines):
                        status, evidence = "partial", f"You have the related skill: {other}"
                        break
            results.append({"skill": raw.strip(), "kind": kind, "status": status,
                            "evidence": evidence or ""})

    def share(items: list[dict]) -> float:
        return sum({"matched": 1, "partial": 0.5}.get(i["status"], 0) for i in items) / len(items)

    required = [r for r in results if r["kind"] == "required"]
    preferred = [r for r in results if r["kind"] == "preferred"]
    ratios = {}
    if required:
        ratios["Required skills"] = share(required)
    if preferred:
        ratios["Preferred skills"] = share(preferred)
    if job.min_years > 0:
        ratios["Experience"] = min(1.0, years / job.min_years)
    main = required or preferred
    if main:
        shown = [r for r in main if any(skills.mentions(l, skills.canonical(r["skill"])) for l in lines)]
        ratios["Project evidence"] = len(shown) / len(main)

    # Parts the job does not mention are left out and the others scaled up to 100.
    total_weight = sum(WEIGHTS[name] for name in ratios)
    parts = [{"part": name, "maximum": round(WEIGHTS[name] * 100 / total_weight, 1),
              "points": round(WEIGHTS[name] * 100 / total_weight * ratio, 1)}
             for name, ratio in ratios.items()]
    return {"score": round(sum(p["points"] for p in parts)), "parts": parts, "skills": results}
