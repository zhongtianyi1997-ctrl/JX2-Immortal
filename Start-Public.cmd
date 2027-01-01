@echo off
cd /d "%~dp0"
where node >nul 2>&1
if errorlevel 1 (
  echo Install Node.js 24.10 or later from nodejs.org and try again.
  pause
  exit /b 1
)
node server\desktop.js --public
if errorlevel 1 pause
