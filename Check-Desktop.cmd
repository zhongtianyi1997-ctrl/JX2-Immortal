@echo off
setlocal
cd /d "%~dp0" || exit /b 1
chcp 65001 >nul
set PYTHONUTF8=1
where py >nul 2>&1
if errorlevel 1 (
  python -B desktop\patch.py check
) else (
  py -3 -B desktop\patch.py check
)
set result=%errorlevel%
pause
exit /b %result%
