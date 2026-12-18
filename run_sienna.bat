@echo off
rem Start Sienna. The first start creates a Python environment in .venv and
rem installs the packages from requirements.txt; later starts reuse it.
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto check
echo Creating the Python environment in .venv - first start only, this takes a few minutes ...
py -3 -m venv .venv >nul 2>&1
if not exist "%PY%" python -m venv .venv
if not exist "%PY%" goto nopython
"%PY%" -m pip install --upgrade pip
:install
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
copy /y requirements.txt .venv\installed-requirements.txt >nul
goto start
:check
rem reinstall when requirements.txt changed, for example after git pull
fc /b requirements.txt .venv\installed-requirements.txt >nul 2>&1
if errorlevel 1 goto install
:start
start "" ".venv\Scripts\pythonw.exe" -m sienna
exit /b 0
:nopython
echo.
echo Python was not found. Install Python 3.10 or newer from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" during the installation. Then start this file again.
pause
exit /b 1
:failed
echo.
echo Installing the Python packages failed. See the messages above.
pause
exit /b 1
