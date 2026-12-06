@echo off
if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
    echo Activated .venv
) else if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
    echo Activated venv
) else (
    echo [ERROR] No virtual environment found. Run setup.bat first.
    exit /b 1
)
