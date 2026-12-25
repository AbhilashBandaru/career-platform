"""Ordering and time budgeting. Pure code, so plans are repeatable."""
import math
from datetime import date

from app.career.catalogue import DEFAULT_HOURS, LEARNING
from app.jobs.skills import canonical


def order(gaps: dict[str, dict], known: set[str]) -> list[dict]:
    """gaps: skill -> {demand, partial, reason}. Prerequisites you lack come first."""
    items: list[dict] = []
    placed: set[str] = set()

    def place(skill: str, reason: str, partial: bool):
        if skill in placed:
            return
        placed.add(skill)
        hours, needs, url = LEARNING.get(skill, (DEFAULT_HOURS, (), ""))
        for need in needs:
            if need not in known:
                info = gaps.get(need)
                place(need, info["reason"] if info else f"Needed before {skill}",
                      info["partial"] if info else False)
        # Knowing a related skill halves the estimate.
        items.append({"skill": skill, "hours": math.ceil(hours / 2) if partial else hours,
                      "reason": reason, "url": url})

    for skill in sorted(gaps, key=lambda s: (-gaps[s]["demand"], s)):
        place(skill, gaps[skill]["reason"], gaps[skill]["partial"])
    return items


def schedule(items: list[dict], hours_per_week: int, deadline: date, today: date,
             hours_done: int = 0) -> list[dict]:
    """Give each item a finishing week. Items past the deadline get week None."""
    weeks = max(0, (deadline - today).days // 7)
    total, full = 0, False
    result = []
    for item in items:
        total += item["hours"]
        full = full or total > weeks * hours_per_week  # nothing later jumps the queue
        result.append(item | {"week": None if full else math.ceil(total / hours_per_week)})
    return result


def known_skills(listed: list[str]) -> set[str]:
    return {canonical(s) for s in listed if s.strip()}
