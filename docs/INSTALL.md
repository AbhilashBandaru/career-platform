# Installing on a Windows PC

Developed and tested on 16 GB RAM with an NVIDIA RTX 4050 (6 GB). Other hardware is untested;
with less graphics memory, AI answers will be slower. Keep at least 15 GB of disk free.

## 1. Install the tools (PowerShell as administrator)

    wsl --install
    winget install -e --id Python.Python.3.12
    winget install -e --id OpenJS.NodeJS.LTS
    winget install -e --id Git.Git
    winget install -e --id Docker.DockerDesktop
    winget install -e --id Ollama.Ollama

Restart the PC, open Docker Desktop, accept its terms and wait until the engine runs.

## 2. Get the code and set up (normal PowerShell, in the project folder)

    powershell -ExecutionPolicy Bypass -File .\scripts\check-prereqs.ps1
    powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1

Setup downloads several GB (database image, packages and models).

## 3. Run

    powershell -ExecutionPolicy Bypass -File .\scripts\serve.ps1

Open http://127.0.0.1:8000. For development, use start.ps1 and port 5173 instead.

## Updating
Stop the app, back up, replace the code, run setup.ps1, start again.

## Backup and restore
    powershell -ExecutionPolicy Bypass -File .\scripts\backup.ps1
    powershell -ExecutionPolicy Bypass -File .\scripts\verify-backup.ps1 .\backups\NAME.zip
    powershell -ExecutionPolicy Bypass -File .\scripts\restore.ps1 .\backups\NAME.zip

Restore replaces all data (it saves the current data first). Backups contain personal data and
are not encrypted. Copy them to another drive, and never commit them to Git.
To move to a new PC: install, run setup.ps1, copy the zip across and restore it.

## Problems
| Symptom | Fix |
|---|---|
| "Port 8000 is already in use" | Close the old backend and worker windows |
| Files or AI tasks stay "Waiting" | The worker window is closed: restart the app |
| "Cannot connect. Is Docker Desktop running?" | Start Docker Desktop, then restart the app |
| "Ollama is not running" | Start Ollama from the Start menu |
| Search models could not be loaded | Connect to the internet and run setup.ps1 again |
| 404 errors after an update | An old backend is still running: close it and restart |
