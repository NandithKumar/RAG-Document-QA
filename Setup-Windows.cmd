@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where node >nul 2>nul || goto :node
where npm.cmd >nul 2>nul || goto :node
node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 22 ? 0 : 1)" || goto :node
if not defined PIP_CACHE_DIR set "PIP_CACHE_DIR=%CD%\.folio-cache\pip"
if not defined npm_config_cache set "npm_config_cache=%CD%\.folio-cache\npm"
if exist ".folio-venv\Scripts\python.exe" goto :install
python -c "import sys;sys.exit(sys.version_info[:2] != (3,11))" >nul 2>nul
if errorlevel 1 (
  py -3.11 -m venv .folio-venv || goto :python
) else (
  python -m venv .folio-venv || goto :python
)
:install
".folio-venv\Scripts\python.exe" -c "import sqlite3,sys;assert sys.version_info[:2]==(3,11);sqlite3.connect(':memory:').execute('CREATE VIRTUAL TABLE t USING fts5(body)')" || goto :python
".folio-venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :failed
".folio-venv\Scripts\python.exe" -m pip check || goto :failed
call npm.cmd --prefix web ci || goto :failed
call npm.cmd --prefix web run build || goto :failed
echo Setup finished. Run Start-Folio.cmd
exit /b 0
:node
echo Install Node.js 24 with npm and reopen your terminal.
exit /b 1
:python
echo Install Python 3.11 with SQLite FTS5 and the Python launcher.
exit /b 1
:failed
echo Setup failed. Check the error above before retrying.
exit /b 1
