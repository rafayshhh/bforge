@echo off
setlocal

if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
) else if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
) else (
    echo [ERROR] No virtual environment found. Run setup.bat first.
    exit /b 1
)

echo ==============================================================================
echo BForge - Running Linter and Test Suite
echo ==============================================================================
python -m flake8 app tests
if errorlevel 1 (
    echo [FAIL] Flake8 lint check failed.
    exit /b 1
)

python -m pytest -q %*
if errorlevel 1 (
    echo [FAIL] Some tests failed.
    exit /b 1
)

echo.
echo [PASS] All lint checks and tests passed!
