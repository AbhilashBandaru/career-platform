# Handover

Architecture: approved 2026-12-23 (Claude Doc "AI Career Intelligence Platform:
Requirements and Architecture").
PC: Windows, Ryzen 7 8845HS, 16 GB RAM, RTX 4050 Laptop 6 GB.

## Milestone 1: CLOSED (passed on the owner's PC, 2026-12-23)
Benchmark: both qwen3.5:4b and 2b run 100% on GPU. 4b kept as default, revisit in M4.
4b first load (63.8 s) and extraction (21.3 s) were slow for unknown reasons: re-measure in M4.

## Milestone 2: api-check passed on the owner's PC (15/15); test.ps1 output not yet seen

## Milestone 3: CLOSED (tests, api-check and real resume text confirmed on the owner's PC)

## Milestones 4 and 5: CLOSED (passed on the owner's PC and committed)
qwen3.5:4b resume skill F1 1.00; qwen3.5:2b 0.50 (dropped). Job eval score not reported.

## Milestone 6: CLOSED (rag_eval 11/11 with MIN_RERANK_SCORE=-20, now the default)

## Milestone 7: CLOSED (tests, api-check, interview_eval 3/3 passed on the owner's PC)

## Milestone 8: api-check passed and committed (c61cf77); test.ps1 output not seen

## Milestone 9: api-check, perf and audit passed, committed (934881c); test.ps1 output not seen

## Current milestone: 10 (release 1.0.0)
State: delivered. WAITING for test.ps1, backup.ps1 and verify-backup.ps1 results from Windows.
restore.ps1 was tested with a stand-in for Docker, not on Windows. CI has never run (not pushed).

## File map
- backend/app: main, health, core/ (config, database, errors), ai/ (Ollama client)
- backend/app/auth: accounts, sessions, CSRF, attempt limit
- backend/app/files: upload checks, parsing, storage; backend/app/worker.py: task queue
- backend/app/ai/structured.py, backend/app/resume: extraction, rules, suggestions
- backend/app/jobs: catalogue (skills.py), matching.py, service
- backend/app/documents: chunking, search, answering; backend/app/ai/embeddings.py
- backend/app/interview: coach (prompts), service (state machine)
- backend/app/career: catalogue, planner (code), coach (draft-check-revise), service
- evals/interview_eval.py, evals/rag_eval.py, evals/resume_extraction.py: skill F1 on invented resumes
- backend/migrations: 0001 pgvector, 0002 accounts, 0003 files, 0004 resumes, 0005 jobs, 0006 documents, 0007 interviews, 0008 career
- backend/tests, frontend/src, evals/benchmark.py, scripts/*.ps1

## Decisions
- Database port 5433 (avoids clashing with a local PostgreSQL).
- pgvector image on PostgreSQL 16.
- Services listen on 127.0.0.1 only.
- Ollama "thinking" mode is off for speed.

- Server-side sessions, Argon2id, login limit kept in memory.

- Parsing runs in a separate process with a 60 s timeout; stale tasks recover after 5 min.
- Uploads are stored in data/uploads (not in Git). 5 MB, 100 files per user.

- The score is rule-based; AI only extracts and rewords, with code checks on both.
- Still to do: re-measure the slow 4b timings.

- Skill catalogue is a code file, not database tables. Partial match = curated related skill;
  embedding similarity can be added with Milestone 6.
- Years of experience are entered by the user, not guessed from dates.

- RAG: bge-small (384) + PostgreSQL full text, rank fusion, MiniLM rerank, top 4.
- Exact vector search (no HNSW index): accurate and fast enough at this size.
- MIN_RERANK_SCORE is -20: the model's own refusal is the main guard.
- Removing a document also removes answers that cite it.

- Interview: 5 questions, at most 3 follow-ups, none on a follow-up; report computed in code.

- Roadmap order and hours are computed in code; AI only writes practice tasks.
- Deferred: a user_skills table (profile is computed on demand).

- scripts/serve.ps1 serves the built page and API together on port 8000.

## After 1.0
Open: browser end-to-end tests; embedding-based skill matching; larger evaluation sets.
