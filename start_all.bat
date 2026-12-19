@echo off
title AI Knowledge Workspace - Launcher
echo ===================================================
echo Launching AI Knowledge Workspace...
echo Backend:  http://127.0.0.1:8000
echo Frontend: http://localhost:5173
echo ===================================================
start "AI Knowledge Backend" cmd /c "%~dp0start_backend.bat"
timeout /t 3 /nobreak >nul
start "AI Knowledge Frontend" cmd /c "%~dp0start_frontend.bat"
timeout /t 2 /nobreak >nul
start http://localhost:5173
echo Services started and browser opened!
