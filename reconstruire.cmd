@echo off
setlocal
cd /d "%~dp0"
".venv\Scripts\python.exe" reconstruire_etude.py %*
exit /b %errorlevel%
