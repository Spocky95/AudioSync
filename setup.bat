@echo off
cd /d "%~dp0"
py -3.12 -c "import sys; assert sys.version_info[:2] == (3, 12)" >nul 2>&1
if errorlevel 1 (
  if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" -m venv .venv
  ) else (
    echo Python 3.12 x64 not found. Install Python 3.12 with the py launcher.
    exit /b 1
  )
) else (
  py -3.12 -m venv .venv
)
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
echo Ready. Run run.bat
