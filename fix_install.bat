@echo off
setlocal
cd /d "%~dp0"
echo Removing the failed virtual environment...
if exist .venv rmdir /s /q .venv
call setup.bat
