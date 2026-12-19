@echo off
title AI Knowledge Workspace - Frontend (React Vite)
echo ===================================================
echo Starting AI Knowledge Workspace Frontend Web App...
echo URL: http://localhost:5173
echo ===================================================
set PATH=C:\Program Files\nodejs;%PATH%
cd /d "%~dp0frontend"
npm run dev
pause
