@echo off
rem Build a stand-alone Sienna.exe with PyInstaller. Result: dist\Sienna\Sienna.exe
rem Copy the whole dist\Sienna folder to share it; Python is not needed to run it.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run run_sienna.bat once first to create the Python environment.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt "pyinstaller>=6.0"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean sienna.spec
if errorlevel 1 goto failed
echo.
echo Done: dist\Sienna\Sienna.exe
pause
exit /b 0
:failed
echo.
echo The build failed. See the messages above.
pause
exit /b 1
