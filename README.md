# AI Career Intelligence Platform

Runs entirely on your own Windows PC.

Run each command from the project folder, in PowerShell:

    powershell -ExecutionPolicy Bypass -File .\scripts\check-prereqs.ps1
    powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
    powershell -ExecutionPolicy Bypass -File .\scripts\test.ps1
    powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1

Model benchmark:

    ollama pull qwen3.5:2b
    .\.venv\Scripts\python.exe -m evals.benchmark qwen3.5:4b qwen3.5:2b

## Manual API checks (while the app is running)

    Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/live      # status: ok
    Invoke-RestMethod http://127.0.0.1:8000/api/v1/health           # status: ok
    curl.exe -i http://127.0.0.1:8000/api/v1/nothing                # 404, code not_found
    curl.exe -i -X POST http://127.0.0.1:8000/api/v1/health         # 405
    curl.exe -i -H "Host: evil.example" http://127.0.0.1:8000/api/v1/health/live   # 400

With Ollama closed, health reports "degraded" (200).
With the database stopped (docker compose stop db), it reports "down" (503).
