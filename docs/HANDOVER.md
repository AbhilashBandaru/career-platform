# Handover

Architecture: approved 2026-12-23 (Claude Doc "AI Career Intelligence Platform:
Requirements and Architecture").
PC: Windows, Ryzen 7 8845HS, 16 GB RAM, RTX 4050 Laptop 6 GB.

## Milestone 1: CLOSED (passed on the owner's PC, 2026-12-23)
Benchmark: both qwen3.5:4b and 2b run 100% on GPU. 4b kept as default, revisit in M4.
4b first load (63.8 s) and extraction (21.3 s) were slow for unknown reasons: re-measure in M4.

## Milestone 2: api-check passed on the owner's PC (15/15); test.ps1 output not yet seen

## Milestone 3: CLOSED (tests, api-check and real resume text confirmed on the owner's PC)

## Milestone 4: CLOSED (tests and api-check passed on the owner's PC)
evals: qwen3.5:4b skill F1 1.00 (4 cases); qwen3.5:2b 0.50, dropped as a fallback.
No feedback yet on extraction from the owner's own resume beyond "fine".

## Current milestone: 5 (Job Intelligence)
State: delivered. WAITING for test.ps1, api-check.ps1 and evals.job_extraction results.
Not yet on GitHub (owner will push later, as a public repository).

## File map
- backend/app: main, health, core/ (config, database, errors), ai/ (Ollama client)
- backend/app/auth: accounts, sessions, CSRF, attempt limit
- backend/app/files: upload checks, parsing, storage; backend/app/worker.py: task queue
- backend/app/ai/structured.py, backend/app/resume: extraction, rules, suggestions
- backend/app/jobs: catalogue (skills.py), matching.py, service
- evals/resume_extraction.py: skill F1 on invented resumes
- backend/migrations: 0001 pgvector, 0002 accounts, 0003 files, 0004 resumes, 0005 jobs
- backend/tests, frontend/src, evals/benchmark.py, scripts/*.ps1

## Decisions
- Database port 5433 (avoids clashing with a local PostgreSQL).
- pgvector image on PostgreSQL 16.
- Services listen on 127.0.0.1 only.
- Ollama "thinking" mode is off for speed.

- Server-side sessions, Argon2id, login limit kept in memory.
- Content security policy is deferred to Milestone 9.

- Parsing runs in a separate process with a 60 s timeout; stale tasks recover after 5 min.
- Uploads are stored in data/uploads (not in Git). 5 MB, 100 files per user.

- The score is rule-based; AI only extracts and rewords, with code checks on both.
- Still to do: re-measure the slow 4b timings.

- Skill catalogue is a code file, not database tables. Partial match = curated related skill;
  embedding similarity can be added with Milestone 6.
- Years of experience are entered by the user, not guessed from dates.

## Next: Milestone 6 (Document Intelligence, RAG)
