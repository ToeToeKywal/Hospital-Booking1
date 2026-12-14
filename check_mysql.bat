@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Virtual environment is missing.
  echo Run fix_install.bat first.
  pause
  exit /b 1
)
set "PY=.venv\Scripts\python.exe"
echo Checking required Python libraries...
%PY% -c "import flask, flask_sqlalchemy, dotenv, pymysql; print('Required libraries: OK')"
if errorlevel 1 (
  echo.
  echo Required libraries are not installed in .venv.
  echo Run fix_install.bat, wait until it says installation completed, then retry.
  pause
  exit /b 1
)
echo Checking .env MySQL configuration...
%PY% -c "from dotenv import load_dotenv; import os; load_dotenv(); u=os.getenv('DATABASE_URL',''); print('DATABASE_URL found: '+('yes' if u else 'no')); print('MySQL mode: '+('yes' if u.startswith('mysql+') else 'no'))"
%PY% -c "from app import app, db; print('Configured database:', app.config['SQLALCHEMY_DATABASE_URI'].split('@')[-1]); db.engine.connect(); print('MySQL connection: OK')"
if errorlevel 1 (
  echo.
  echo MySQL connection failed. Check that MySQL Server is running and .env has the correct username, password, host, port, and database.
) else (
  echo MySQL connection is working.
)
pause
