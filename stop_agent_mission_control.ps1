$ErrorActionPreference = "SilentlyContinue"

$portListeners = Get-NetTCPConnection -LocalPort 8765 -State Listen
foreach ($listener in $portListeners) {
  Stop-Process -Id $listener.OwningProcess -Force
  Write-Host "Stopped process on port 8765: $($listener.OwningProcess)"
}

Get-Process -Name "AgentMissionControl" | Stop-Process -Force

Write-Host "Agent Mission Control stopped."
