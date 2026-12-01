@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Policy RAG Web

set "PY=%~dp0.venv\Scripts\python.exe"

if not exist "%PY%" (
  echo [X] Cannot find .venv\Scripts\python.exe
  echo     This file must stay in the project folder.
  pause
  exit /b 1
)

if not exist "%~dp0data\rag_chunks.json" (
  echo [X] data\rag_chunks.json is missing.
  echo     Run build_chunks.py first.
  pause
  exit /b 1
)

start "" /b cmd /c "timeout /t 4 >nul && start http://127.0.0.1:8000"

echo.
echo   Starting policy assistant on http://127.0.0.1:8000
echo   Close this window or press Ctrl+C to stop.
echo.

"%PY%" web_app.py

pause
