@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".folio-venv\Scripts\python.exe" goto :setup
if not exist "web\dist\index.html" goto :setup
echo Open http://127.0.0.1:8000 after the server starts. Stop with Ctrl+C.
".folio-venv\Scripts\python.exe" app.py %*
exit /b %errorlevel%
:setup
echo Run Setup-Windows.cmd first.
exit /b 1
