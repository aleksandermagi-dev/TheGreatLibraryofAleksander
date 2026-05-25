$ErrorActionPreference = "Stop"

python -m PyInstaller `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --name AgentMissionControl `
  --add-data "public;public" `
  app.py

if (Test-Path ".\build") {
  Remove-Item ".\build" -Recurse -Force
}

if (Test-Path ".\AgentMissionControl.spec") {
  Remove-Item ".\AgentMissionControl.spec" -Force
}

Write-Host ""
Write-Host "Built dist\AgentMissionControl.exe"
Write-Host "Run it to start Agent Mission Control at http://127.0.0.1:8765"
