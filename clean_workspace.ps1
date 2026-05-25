$ErrorActionPreference = "Stop"

$paths = @(
  ".\build",
  ".\__pycache__",
  ".\AgentMissionControl.spec"
)

foreach ($path in $paths) {
  if (Test-Path $path) {
    Remove-Item $path -Recurse -Force
    Write-Host "Removed $path"
  }
}

Get-ChildItem -Path . -Recurse -Directory -Filter "__pycache__" | ForEach-Object {
  Remove-Item $_.FullName -Recurse -Force
  Write-Host "Removed $($_.FullName)"
}

Write-Host "Workspace cleanup complete. dist\AgentMissionControl.exe and data are preserved."
