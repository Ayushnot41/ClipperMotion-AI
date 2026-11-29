param(
    [int]$Port = $(if ($env:PORT) { [int]$env:PORT } else { 8000 }),
    [string]$HostAddr = $(if ($env:PORT) { "0.0.0.0" } else { "127.0.0.1" })
)

$ErrorActionPreference = "Stop"
$BackendDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location (Split-Path -Parent $BackendDir)

foreach ($dir in @("data", "storage\uploads", "storage\media", "storage\exports", "storage\projects", "tmp", ".cache\uv", ".cache\pip", ".cache\hf", ".cache\torch", ".cache\pytest")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $BackendDir $dir) | Out-Null
}

# Stop any stale process already bound to $Port so [Errno 10048] never happens on restart
$listeners = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique
foreach ($procId in $listeners) {
    if ($procId -and $procId -ne $PID) {
        Write-Output "Freeing existing listener PID $procId on port $Port..."
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
    }
}
$waitDeadline = (Get-Date).AddSeconds(5)
while ((Get-Date) -lt $waitDeadline -and (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)) {
    Start-Sleep -Milliseconds 150
}

$env:BACKEND_ROOT = $BackendDir
$env:CLIPPER_DATA = Join-Path $BackendDir "data"
$env:CLIPPER_STORAGE = Join-Path $BackendDir "storage"
$env:UV_CACHE_DIR = Join-Path $BackendDir ".cache\uv"
$env:PIP_CACHE_DIR = Join-Path $BackendDir ".cache\pip"
$env:HF_HOME = Join-Path $BackendDir ".cache\hf"
$env:HF_HUB_CACHE = Join-Path $BackendDir ".cache\hf"
$env:HUGGINGFACE_HUB_CACHE = Join-Path $BackendDir ".cache\hf"
$env:TORCH_HOME = Join-Path $BackendDir ".cache\torch"
$env:XDG_CACHE_HOME = Join-Path $BackendDir ".cache"
$env:PYTEST_DEBUG_TEMPROOT = Join-Path $BackendDir "tmp"
$env:TEMP = Join-Path $BackendDir "tmp"
$env:TMP = Join-Path $BackendDir "tmp"
$env:TMPDIR = Join-Path $BackendDir "tmp"
$env:PYTHONUTF8 = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONNOUSERSITE = "1"
if (-not $env:CLIPPER_LOCAL) { $env:CLIPPER_LOCAL = "1" }
if (-not $env:CLIPPER_REQUIRE_AUTH) { $env:CLIPPER_REQUIRE_AUTH = "0" }
if (-not $env:CLIPPER_PUBLIC_URL) { $env:CLIPPER_PUBLIC_URL = "http://localhost:$Port" }
if (-not $env:CLIPPER_MODEL) { $env:CLIPPER_MODEL = "tiny.en" }

$VenvPy = Join-Path $BackendDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    throw "Missing backend\.venv. Run first-time setup with uv venv and uv pip install -r backend\requirements.txt."
}

& $VenvPy -m uvicorn backend.app:app --host $HostAddr --port $Port
