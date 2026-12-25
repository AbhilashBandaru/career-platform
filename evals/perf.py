"""How fast are the non-AI requests on this PC? Target: 95% under 500 ms.

Start the app first. Usage (from the project root): python -m evals.perf
"""
import sys
import time
import uuid

import httpx

BASE = "http://127.0.0.1:8000/api/v1"
PATHS = ["/health/live", "/auth/me", "/files", "/resumes", "/jobs", "/collections",
         "/interviews", "/career/goals", "/career/dashboard"]
ROUNDS = 40
TARGET_MS = 500


def p95(samples: list[float]) -> float:
    return sorted(samples)[max(0, int(round(0.95 * len(samples))) - 1)]


def main() -> int:
    password = uuid.uuid4().hex
    with httpx.Client(base_url=BASE, timeout=30, trust_env=False) as client:
        created = client.post("/auth/register", json={
            "email": f"perf-{uuid.uuid4().hex[:8]}@example.com", "password": password})
        created.raise_for_status()
        client.headers["X-CSRF-Token"] = created.json()["csrf_token"]
        slow = 0
        try:
            for path in PATHS:
                times = []
                for _ in range(ROUNDS):
                    started = time.perf_counter()
                    client.get(path).raise_for_status()
                    times.append((time.perf_counter() - started) * 1000)
                ok = p95(times) < TARGET_MS
                slow += not ok
                print(f"{'ok  ' if ok else 'SLOW'} {path:<20} 95% under {p95(times):6.1f} ms")
        finally:
            client.request("DELETE", "/auth/me", json={"password": password})
    print("All within target." if not slow else f"{slow} path(s) over {TARGET_MS} ms.")
    print("Note: measured on an almost empty account.")
    return 1 if slow else 0


if __name__ == "__main__":
    sys.exit(main())
