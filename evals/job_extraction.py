"""Does the model separate required from preferred skills? All adverts are invented.

Usage (from the project root): python -m evals.job_extraction
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.ai.structured import AIError, generate  # noqa: E402
from app.jobs.schemas import JobData  # noqa: E402
from app.jobs.service import EXTRACT  # noqa: E402
from app.jobs.skills import canonical  # noqa: E402
from evals.resume_extraction import f1  # noqa: E402

CASES = [
    ("Python developer. You must know Python, Django and SQL. Docker is a plus. 1+ years.",
     {"python", "django", "sql"}, {"docker"}, 1),
    ("Data Analyst, Example Retail. Requirements: Excel, Power BI, statistics. "
     "Good to have: Python. Freshers welcome.", {"excel", "power bi", "statistics"}, {"python"}, 0),
    ("We need a frontend engineer with 3 years of experience in React, TypeScript and CSS. "
     "Bonus points for Figma and GraphQL.", {"react", "typescript", "css"}, {"figma", "graphql"}, 3),
]


def main() -> int:
    scores = []
    for number, (text, required, preferred, years) in enumerate(CASES, 1):
        try:
            data = generate(EXTRACT.format(text=text), JobData)
        except AIError as exc:
            print(f"case {number}: FAILED ({exc})")
            scores += [0.0, 0.0]
            continue
        found = [{canonical(s) for s in data.required_skills}, {canonical(s) for s in data.preferred_skills}]
        scores += [f1(required, found[0]), f1(preferred, found[1])]
        print(f"case {number}: required {scores[-2]:.2f}, preferred {scores[-1]:.2f}, "
              f"years {data.min_years:g} (expected {years})")
    print(f"average F1: {sum(scores) / len(scores):.2f} (target 0.80)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
