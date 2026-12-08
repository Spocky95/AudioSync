@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call setup.bat
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pytest -q
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m scripts.build_icon
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean AudioSync.spec
if errorlevel 1 exit /b 1
echo Built dist\AudioSync\AudioSync.exe - distribute the whole AudioSync folder.
