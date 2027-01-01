@echo off
setlocal

echo === SIST v3.3 Evaluation Sandbox Launcher ===

where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker is not installed or not in PATH.
    pause
    exit /b 1
)

if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo [INFO] Created .env from .env.example.
        echo [ACTION] Edit .env with secure passwords before re-running this script.
        pause
        exit /b 1
    ) else (
        echo [ERROR] Missing .env and .env.example.
        pause
        exit /b 1
    )
)

set "COMPOSE_ARGS="
if /I "%~1"=="--tools" (
    set "COMPOSE_ARGS=--profile tools"
    echo [INFO] Starting stack with pgAdmin enabled...
) else (
    echo [INFO] Starting core stack ^(use "start.bat --tools" to include pgAdmin^)...
)

docker compose %COMPOSE_ARGS% up --build -d
if errorlevel 1 (
    echo [ERROR] Docker Compose failed to start.
    pause
    exit /b 1
)

echo.
echo [OK] SIST v3.3 Sandbox is starting up:
echo   - Gateway API (/bake, /health): http://localhost:8000/health
echo   - Thinktank UI (/extract):      http://localhost:8001/
if /I "%~1"=="--tools" (
    echo   - pgAdmin:                      http://localhost:8080/
)
echo.
pause
