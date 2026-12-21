@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 (
        echo Python 3.12 was not found. Install Python 3.12 and try again.
        pause
        exit /b 1
    )
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo Dependency installation failed.
    pause
    exit /b 1
)

if not exist ".env" copy ".env.example" ".env" >nul

echo.
echo Starting Fuel Price Intelligence...
echo Open http://127.0.0.1:3000 in your browser.
echo API documentation: http://127.0.0.1:3000/docs
echo.
python -m uvicorn backend.main:app --host 127.0.0.1 --port 3000
pause
