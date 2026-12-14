@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo ============================================
echo HorizonCare Hospital Management - Setup
echo ============================================

set "PYTHON_CMD="
where python >nul 2>nul
if not errorlevel 1 set "PYTHON_CMD=python"
if not defined PYTHON_CMD (
  where py >nul 2>nul
  if not errorlevel 1 set "PYTHON_CMD=py -3"
)
if not defined PYTHON_CMD (
  echo.
  echo Python was not found on this computer.
  echo.
  echo Please install Python 3.11 or newer from:
  echo https://www.python.org/downloads/windows/
  echo.
  echo IMPORTANT: During installation, tick:
  echo     Add python.exe to PATH
  echo.
  echo Then close and reopen Command Prompt and run setup.bat again.
  pause
  exit /b 1
)

echo Using %PYTHON_CMD%
echo Installing greenlet 3.2.3 as a pre-built binary wheel...
if not exist .venv (
  echo Creating virtual environment...
  %PYTHON_CMD% -m venv .venv
  if errorlevel 1 (
    echo Could not create the virtual environment.
    pause
    exit /b 1
  )
)
call .venv\Scripts\activate.bat
if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel
)
python -m pip install --upgrade pip
pip install --only-binary=greenlet -r requirements.txt
if errorlevel 1 (
  echo Library installation failed. Check your internet connection.
  pause
  exit /b 1
)
if not exist .env (
  copy /Y .env.example .env >nul
)
echo.
echo Libraries installed successfully.
echo.
echo NEXT STEPS:
echo 1. Edit .env if you will use MySQL Workbench.
echo 2. Run setup_admin.bat to create your real admin and hospital records.
echo 3. Run run.bat to start the application.
echo.
pause
