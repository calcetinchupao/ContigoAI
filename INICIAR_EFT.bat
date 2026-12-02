@echo off
cd /d "%~dp0"
echo ContigoAI EFT - Chat: http://127.0.0.1:8000
echo Dashboard: http://127.0.0.1:8000/observabilidad
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --no-access-log
if errorlevel 1 (
  echo No se pudo iniciar. Revisa README.md y las dependencias.
  pause
)
