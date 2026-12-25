# Architecture (as built)

    Browser (React) -> FastAPI -> PostgreSQL + pgvector
                                        ^
                      Worker process ---+--> Ollama (LLM), FastEmbed (search models)
    Uploaded files: data/uploads

The web server stores a task for slow work; the worker takes it, one at a time.

| Folder in backend/app | Job |
|---|---|
| core | settings, database, errors, security |
| auth, files | accounts; upload checks and text extraction |
| resume, jobs | extraction, rules, skill matching |
| documents | chunking, hybrid search, reranking, cited answers |
| interview, career | bounded state machine; planner with draft-check-revise |
| ai | the only code that talks to the models |

Principle: code decides anything that must be exact (scores, order, hours, permissions);
the model reads and writes language, and its output is validated.

## Differences from the approved design
- Skill catalogue and learning links are code files, not database tables.
- Partial skill matches use a curated list of related skills, not embedding similarity.
- Vector search is exact (no vector index).
- No table of AI runs; only resume extraction records the model and prompt version.
- No browser end-to-end tests (Playwright). Frontend tests run in a simulated browser.
- Only the database runs in Docker; the app runs directly on Windows.
