@echo off
rem Get the latest version of Sienna from GitHub and start it.
cd /d "%~dp0"
git pull
if errorlevel 1 (
  echo.
  echo git pull failed. See the message above.
  pause
  exit /b 1
)
call run_sienna.bat
