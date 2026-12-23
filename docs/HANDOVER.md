# Handover

Architecture: approved 2026-12-23 (Claude Doc "AI Career Intelligence Platform:
Requirements and Architecture").
PC: Windows, Ryzen 7 8845HS, 16 GB RAM, RTX 4050 Laptop 6 GB.

## Current milestone: 1 (skeleton, database, health check, benchmark)
State: files delivered. WAITING for the owner's results from Windows.

Needed to close it:
1. Output of check-prereqs.ps1, setup.ps1 and test.ps1
2. Output of the benchmark for qwen3.5:4b and qwen3.5:2b
3. The status page opens and shows both items ready

## File map
- backend/app: main, health, core/ (config, database, errors), ai/ (Ollama client)
- backend/migrations: 0001 enables pgvector
- backend/tests, frontend/src, evals/benchmark.py, scripts/*.ps1

## Decisions
- Database port 5433 (avoids clashing with a local PostgreSQL).
- pgvector image on PostgreSQL 16.
- Services listen on 127.0.0.1 only.
- Ollama "thinking" mode is off for speed.

## Next: Milestone 2 (accounts, security base, app layout)
