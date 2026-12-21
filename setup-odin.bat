@echo off
setlocal
cd /d "%~dp0"
where uv >nul 2>&1 || goto missing
where node >nul 2>&1 || goto missing
where pnpm >nul 2>&1 || goto missing
echo Installing ODIN and Xerxes Studio...
set "PYTHONPATH=%CD%\src;%PYTHONPATH%"
uv sync --no-install-project --frozen --inexact --extra odin || goto failed
call pnpm install --frozen-lockfile || goto failed
if /i "%~1"=="--setup-only" exit /b 0
.venv\Scripts\python.exe scripts\start_odin.py
if errorlevel 1 goto failed
exit /b 0
:missing
echo Install uv, Node.js and pnpm first. See setup.md.
:failed
echo ODIN setup or startup failed. Review the message above.
pause
exit /b 1
