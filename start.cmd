@echo off
cd /d "%~dp0"
if exist .llm\Qwen3-4B-Instruct-2507-Q4_K_M.gguf powershell -NoProfile -ExecutionPolicy Bypass -File .\.llm\start-llm.ps1
powershell -NoProfile -Command "try { $null = Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8765/ -TimeoutSec 2; exit 0 } catch { exit 1 }"
if not errorlevel 1 (
    start "" http://127.0.0.1:8765/
    exit /b
)
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python.exe -c "import flask, waitress, twilio, dotenv, PIL" 2>nul || .venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe server.py --open
pause
