"""Fixed quality rules and fact checks. No AI here, so results are repeatable."""
import re

from app.resume.schemas import ResumeData

ACTION_VERBS = set("""achieved added analysed analyzed automated built collaborated conducted configured
coordinated created debugged delivered deployed designed developed documented drove enabled engineered
established evaluated fixed implemented improved increased integrated launched led maintained managed
mentored migrated modelled modeled optimised optimized organised organized planned presented produced
reduced refactored researched resolved secured shipped simplified solved streamlined tested trained
wrote""".split())


def _plain(text: str) -> str:
    return re.sub(r"[^a-z0-9+#]+", "", text.lower())


def unverified_values(values: list[str], source: str) -> list[str]:
    """Values the AI returned that cannot be found in the text. The user must check these."""
    haystack = _plain(source)
    return list(dict.fromkeys(v for v in values if _plain(v) and _plain(v) not in haystack))


def unverified(data: ResumeData, source: str) -> list[str]:
    values = [data.name, data.email, data.phone, *data.links, *data.skills, *data.certifications]
    for item in data.education:
        values += [item.institution, item.degree, item.years]
    for job in data.experience:
        values += [job.title, job.organisation, *job.bullets]
    for project in data.projects:
        values += [project.name, *project.technologies, *project.bullets]
    return unverified_values(values, source)


def bullets(data: ResumeData) -> list[str]:
    return [b for item in [*data.experience, *data.projects] for b in item.bullets if b.strip()]


def _starts_with_action(bullet: str) -> bool:
    words = re.findall(r"[A-Za-z]+", bullet)
    return bool(words) and words[0].lower() in ACTION_VERBS


def analyse(data: ResumeData, source: str) -> dict:
    """Score out of 100. Each lost point has a finding that explains it."""
    rules, findings = [], []

    def add(rule: str, maximum: int, earned: int, message: str, evidence: list[str] | None = None):
        rules.append({"rule": rule, "points": earned, "maximum": maximum})
        if earned < maximum:
            for quote in evidence or [""]:
                findings.append({"rule": rule, "message": message, "evidence": quote})

    add("Email", 10, 10 if data.email.strip() else 0, "Add an email address.")
    add("Phone", 5, 5 if data.phone.strip() else 0, "Add a phone number.")
    add("Profile links", 5, 5 if data.links else 0, "Add a GitHub, LinkedIn or portfolio link.")
    skills = len([s for s in data.skills if s.strip()])
    add("Skills", 15, min(15, skills * 3), "List at least five relevant skills.")
    add("Education", 10, 10 if data.education else 0, "Add your education.")
    add("Experience or projects", 20, 20 if bullets(data) else 0,
        "Describe at least one job or project with bullet points.")

    lines = bullets(data)
    weak = [b for b in lines if not _starts_with_action(b)]
    plain = [b for b in lines if not re.search(r"\d", b)]
    add("Action verbs", 10, round(10 * (len(lines) - len(weak)) / len(lines)) if lines else 0,
        "Start with an action verb such as Built, Designed or Reduced.", weak)
    add("Measurable results", 15, round(15 * (len(lines) - len(plain)) / len(lines)) if lines else 0,
        "Add a real result or number, only if you know it.", plain)
    words = len(source.split())
    add("Length", 10, 10 if 150 <= words <= 900 else 0,
        f"The resume has {words} words. Aim for 150 to 900.")
    return {"score": sum(r["points"] for r in rules), "rules": rules, "findings": findings}


def is_faithful(original: str, rewrite: str) -> bool:
    """Refuse a rewrite with a number or name/technology that the original bullet lacks."""
    if not rewrite.strip() or _plain(rewrite) == _plain(original):
        return False
    if set(re.findall(r"\d+", rewrite)) - set(re.findall(r"\d+", original)):
        return False
    known = {_plain(w) for w in re.findall(r"[\w+#.]+", original)}
    words = re.findall(r"[\w+#.]+", rewrite)[1:]  # the first word is capitalised anyway
    return all(_plain(w) in known for w in words if any(c.isupper() for c in w))
