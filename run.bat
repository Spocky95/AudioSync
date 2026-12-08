@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call setup.bat
if errorlevel 1 exit /b 1
start "AudioSync" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0main.py"
exit /b
