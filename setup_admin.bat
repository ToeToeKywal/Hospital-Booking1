@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Python environment is missing. Run setup.bat first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
echo ============================================
echo Create Global Admin Account
 echo ============================================
echo.
echo Password and confirmation will be visible while typing for this school project.
echo.
python setup_admin.py
pause
