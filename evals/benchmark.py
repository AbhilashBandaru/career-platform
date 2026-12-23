"""Measure local models on this PC. All resume data here is invented.

Usage (from the project root): python -m evals.benchmark qwen3.5:4b qwen3.5:2b
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.ai.ollama import OllamaClient, OllamaError  # noqa: E402
from app.core.config import get_settings  # noqa: E402

SAMPLE = (
    "Asha Verma\nasha.verma@example.com\n"
    "Education: B.Tech Computer Science, 2025\n"
    "Skills: Python, SQL, Git, FastAPI\n"
    "Project: Built a library management API with FastAPI and PostgreSQL."
)
EXPECTED_SKILLS = {"python", "sql", "git", "fastapi"}
SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "email": {"type": "string"},
        "skills": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["name", "email", "skills"],
}
TASKS = [
    ("extraction", "Extract name, email and the listed skills as JSON.\n\n" + SAMPLE, SCHEMA),
    ("rewrite", "Improve this resume line without inventing facts or numbers: "
                "'Built a library management API with FastAPI and PostgreSQL.'", None),
    ("interview", "Ask one interview question about this project and explain what a good "
                  "answer covers:\n\n" + SAMPLE, None),
]


def score_extraction(content: str) -> float:
    """1.0 = name, email and all four skills correct; extra skills lower the score."""
    try:
        data = json.loads(content)
        skills = {s.strip().lower() for s in data["skills"]}
        correct = int(data["name"].strip() == "Asha Verma")
        correct += int(data["email"].strip().lower() == "asha.verma@example.com")
    except (ValueError, KeyError, TypeError, AttributeError):
        return 0.0
    correct += len(skills & EXPECTED_SKILLS)
    return round(correct / (2 + len(EXPECTED_SKILLS | skills)), 2)


def tokens_per_second(reply: dict) -> float:
    duration_ns = reply.get("eval_duration") or 0
    return round(reply.get("eval_count", 0) / (duration_ns / 1e9), 1) if duration_ns else 0.0


def gpu_percent(client: OllamaClient, model: str) -> int | None:
    for running in client.running_models():
        if running.get("name") == model and running.get("size"):
            return round(100 * running.get("size_vram", 0) / running["size"])
    return None


def benchmark(client: OllamaClient, model: str) -> dict:
    started = time.perf_counter()
    client.chat(model, "Reply with the word ready.")
    result = {"model": model, "load_seconds": round(time.perf_counter() - started, 1),
              "gpu_percent": gpu_percent(client, model), "tasks": []}
    for name, prompt, schema in TASKS:
        started = time.perf_counter()
        reply = client.chat(model, prompt, schema)
        content = reply.get("message", {}).get("content", "")
        task = {"task": name, "seconds": round(time.perf_counter() - started, 1),
                "tokens_per_second": tokens_per_second(reply), "output": content}
        if name == "extraction":
            task["score"] = score_extraction(content)
        result["tasks"].append(task)
    return result


def main(models: list[str]) -> int:
    settings = get_settings()
    client = OllamaClient(settings.ollama_url)
    results, failed = [], False
    for model in models or [settings.ollama_model]:
        print(f"\nTesting {model} ...", flush=True)
        try:
            result = benchmark(client, model)
        except OllamaError as exc:
            print(f"  FAILED: {exc}")
            failed = True
            continue
        results.append(result)
        print(f"  first load: {result['load_seconds']} s, on GPU: {result['gpu_percent']}%")
        for task in result["tasks"]:
            extra = f", score {task['score']}" if "score" in task else ""
            print(f"  {task['task']}: {task['seconds']} s, "
                  f"{task['tokens_per_second']} tokens/s{extra}")
    if results:
        folder = Path(__file__).parent / "results"
        folder.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        path = folder / f"benchmark-{stamp}.json"
        path.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"\nSaved: {path}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
