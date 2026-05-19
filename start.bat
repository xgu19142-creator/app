@echo off
chcp 65001 >nul
echo ========================================
echo  财务分析 App - 一键启动
echo ========================================
echo.

REM 启动后端（使用项目内 venv，避免依赖冲突）
echo [1/2] 启动后端 (port 8000)...
start "Finance-Backend" cmd /k "cd /d %~dp0backend && .venv\Scripts\python.exe -m uvicorn main:app --reload --host 0.0.0.0 --port 8000"

REM 等待 2 秒让后端先启动
timeout /t 2 /nobreak >nul

REM 启动前端
echo [2/2] 启动前端 (port 3000)...
start "Finance-Frontend" cmd /k "cd /d %~dp0frontend && pnpm dev"

echo.
echo 已在两个新窗口中启动服务：
echo   - 后端 Swagger: http://localhost:8000/docs
echo   - 前端页面:     http://localhost:3000
echo.
pause
