# AI Career Intelligence Platform

A private, local web app for job seekers. It runs on your own Windows PC with local AI models:
no paid services, and your documents stay on your machine.

- **Resume Intelligence**: reads your resume, scores it with fixed rules, suggests wording.
- **Job Intelligence**: explains how your resume matches a job description.
- **Interview Intelligence**: mock interviews with follow-ups and feedback.
- **Document Intelligence**: questions about your files, answered with page citations (RAG).
- **Career Roadmaps**: a learning plan from your skill gaps, hours and deadline.

Built with FastAPI, PostgreSQL + pgvector, React, TypeScript, Ollama and FastEmbed.

## Quick start

    powershell -ExecutionPolicy Bypass -File .\scripts\check-prereqs.ps1
    powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
    powershell -ExecutionPolicy Bypass -File .\scripts\serve.ps1

Then open http://127.0.0.1:8000

## Documentation
- [Install](docs/INSTALL.md)
- [User guide](docs/USER_GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Quality, security and known limits](docs/QUALITY.md)

AI output can be wrong. Scores are guidance, not hiring predictions.
