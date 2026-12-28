# Run from Windows PowerShell. Uses the project-local environment.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create virtual environment." }
}
$Python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $Python -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
& $Python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "Unit tests failed." }
& $Python -m PyInstaller --clean --noconfirm --onefile --windowed --name TypeFlow main.py
if ($LASTEXITCODE -ne 0) { throw "Build failed." }
Write-Host "Built dist\TypeFlow.exe"
