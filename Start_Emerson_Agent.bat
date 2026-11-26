@echo off
title Emerson Automation Solutions - Product AI Agent
color 0B

echo ===============================================================================
echo        EMERSON AUTOMATION SOLUTIONS - PRODUCT AI AGENT
echo        Specializing in: Midstream Software, Energy & Transportation
echo ===============================================================================
echo.
echo [1/3] Checking Python environment...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH!
    pause
    exit /b
)

echo [2/3] Starting Emerson FastAPI Web Server on http://localhost:8000 ...
start /B python -m uvicorn server:app --host 127.0.0.1 --port 8000

echo [3/3] Opening Emerson Web Portal in your default browser...
timeout /t 3 /nobreak >nul
start http://localhost:8000

echo.
echo ===============================================================================
echo Server is running!
echo Web UI: http://localhost:8000
echo Knowledge Base: 476 documents (1.05 GB)
echo ChromaDB Vectors: 2,217 indexed
echo.
echo Press Ctrl+C in this window or close it to stop the server.
echo ===============================================================================
echo.

pause

