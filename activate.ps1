# Activate BlogForge Python virtual environment in PowerShell
if (Test-Path ".venv\Scripts\Activate.ps1") {
    & .\.venv\Scripts\Activate.ps1
    Write-Host "Activated .venv" -ForegroundColor Green
} elseif (Test-Path "venv\Scripts\Activate.ps1") {
    & .\venv\Scripts\Activate.ps1
    Write-Host "Activated venv" -ForegroundColor Green
} else {
    Write-Host "[ERROR] No virtual environment found. Run .\setup.bat first." -ForegroundColor Red
    exit 1
}
