@echo off
cd /d "%~dp0" || exit /b 1
".venv\Scripts\python.exe" -X utf8 -B -m v13.web --port 8760 --kb .tools/demo-8760
if errorlevel 1 pause
