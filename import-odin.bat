@echo off
setlocal
cd /d "%~dp0"
call setup-odin.bat --setup-only
if errorlevel 1 exit /b 1
set "PYTHONPATH=%CD%\src;%PYTHONPATH%"
.venv\Scripts\python.exe scripts\import_odin.py
if errorlevel 1 pause
