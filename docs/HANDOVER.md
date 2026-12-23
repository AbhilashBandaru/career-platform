# Handover

Architecture: approved 2026-12-23 (Claude Doc "AI Career Intelligence Platform:
Requirements and Architecture").
PC: Windows, Ryzen 7 8845HS, 16 GB RAM, RTX 4050 Laptop 6 GB.

## Milestone 1: CLOSED (passed on the owner's PC, 2026-12-23)
Benchmark: both qwen3.5:4b and 2b run 100% on GPU. 4b kept as default, revisit in M4.
4b first load (63.8 s) and extraction (21.3 s) were slow for unknown reasons: re-measure in M4.

## Current milestone: 2 (accounts, security base, app layout)
State: delivered. WAITING for test.ps1 and api-check.ps1 results from Windows.
Not yet on GitHub (owner will push later, as a public repository).

## File map
- backend/app: main, health, core/ (config, database, errors), ai/ (Ollama client)
- backend/app/auth: accounts, sessions, CSRF, attempt limit
- backend/migrations: 0001 pgvector, 0002 accounts
- backend/tests, frontend/src, evals/benchmark.py, scripts/*.ps1

## Decisions
- Database port 5433 (avoids clashing with a local PostgreSQL).
- pgvector image on PostgreSQL 16.
- Services listen on 127.0.0.1 only.
- Ollama "thinking" mode is off for speed.

- Server-side sessions, Argon2id, login limit kept in memory.
- Content security policy is deferred to Milestone 9.

## Next: Milestone 3 (file upload, task queue, parsing)
