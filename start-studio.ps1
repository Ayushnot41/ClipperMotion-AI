param(
    [int]$FrontendPort = 3000,
    [int]$BackendPort = 8000
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

if (-not (Test-Path (Join-Path $RootDir ".next"))) {
    Write-Output "Building Next.js production app..."
    npm run build
}

foreach ($port in @($FrontendPort)) {
    $listeners = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($procId in $listeners) {
        if ($procId -and $procId -ne $PID) {
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        }
    }
}

Write-Output "Starting ClipperMotion Backend on http://127.0.0.1:$BackendPort..."
Start-Process powershell -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$RootDir\backend\start.ps1`" -Port $BackendPort" -WindowStyle Normal

Write-Output "Starting ClipperMotion Studio UI on http://localhost:$FrontendPort..."
$nextBin = Join-Path $RootDir "node_modules\next\dist\bin\next"
& node $nextBin start -p $FrontendPort -H 127.0.0.1
