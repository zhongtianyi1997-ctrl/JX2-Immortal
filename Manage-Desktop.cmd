@echo off
setlocal
cd /d "%~dp0" || exit /b 1
chcp 65001 >nul
set PYTHONUTF8=1
where py >nul 2>&1
if errorlevel 1 (
  python -B desktop\manager.py
) else (
  py -3 -B desktop\manager.py
)
set result=%errorlevel%
if not "%result%"=="0" pause
exit /b %result%
