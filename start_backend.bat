@echo off
title AI Knowledge Workspace - Backend (FastAPI)
echo ===================================================
echo Starting AI Knowledge Workspace Backend API...
echo API endpoint: http://127.0.0.1:8000
echo Health check: http://127.0.0.1:8000/api/health
echo Swagger Docs: http://127.0.0.1:8000/docs
echo ===================================================
set PYTHONPATH=%~dp0backend
"%~dp0.venv\Scripts\python.exe" -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
pause
