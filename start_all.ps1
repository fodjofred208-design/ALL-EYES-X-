<#
ALL EYES X — unified Windows development launcher.
Starts Flask, Caddy and the local agent with separate logs. Development mode
starts Vite; -Stable uses a built dashboard and skips Vite.
Components remain runnable individually.
#>
param(
  [switch]$NoCaddy,
  [switch]$NoClient,
  [switch]$Serve,
  [switch]$Stable,
  [string]$Python = "python",
  [string]$Npm = "npm.cmd",
  [string]$Caddy = "caddy.exe",
  [string]$Tailscale = "tailscale.exe",
  [string]$ServerUrl = "http://127.0.0.1:5000"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
# Prefer the project environment, matching the documented dependency install.
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if ($Python -eq "python" -and (Test-Path $VenvPython)) { $Python = $VenvPython }
$LogDir = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

function Test-Port([int]$Port) {
  try {
    $client = New-Object Net.Sockets.TcpClient
    $iar = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
    $ok = $iar.AsyncWaitHandle.WaitOne(250, $false)
    if ($ok) { $client.EndConnect($iar) }
    $client.Close()
    return $ok
  } catch { return $false }
}

function Wait-AexPort([string]$Name, [int]$Port, [int]$Seconds = 30) {
  $deadline = (Get-Date).AddSeconds($Seconds)
  do {
    if (Test-Port $Port) { return }
    Start-Sleep -Milliseconds 500
  } while ((Get-Date) -lt $deadline)
  throw "$Name did not listen on port $Port within $Seconds seconds. Check logs\$Name.err.log and logs\$Name.out.log."
}

function Start-AexProcess([string]$Name, [string]$FilePath, [string]$Arguments, [string]$WorkingDirectory, [int]$Port = 0) {
  if ($Port -gt 0 -and (Test-Port $Port)) {
    Write-Host "[SKIP] $Name already appears to be listening on port $Port" -ForegroundColor Yellow
    return
  }
  $Out = Join-Path $LogDir "$Name.out.log"
  $Err = Join-Path $LogDir "$Name.err.log"
  Write-Host "[START] $Name" -ForegroundColor Green
  Write-Host "        logs: $Out / $Err" -ForegroundColor DarkGray
  Start-Process -FilePath $FilePath -ArgumentList $Arguments -WorkingDirectory $WorkingDirectory -RedirectStandardOutput $Out -RedirectStandardError $Err -WindowStyle Minimized | Out-Null
}

Write-Host "=============================================" -ForegroundColor Green
Write-Host " ALL EYES X — Launcher" -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Green
Write-Host "Root: $Root"
Write-Host "Logs: $LogDir"

# Stable mode must not silently reuse an existing Caddy with development routes.
# Identify and stop an existing port owner manually; never terminate it here.
if ($Stable) {
  $Index = Join-Path $Root "dist\index.html"
  if (-not (Test-Path $Index)) {
    throw "Stable mode needs a built dashboard. Run npm ci and npm run build from the project root first."
  }
  # Check the bundles referenced by this exact index, not just any old JS file.
  $IndexHtml = Get-Content -Path $Index -Raw
  $AssetMatches = [regex]::Matches($IndexHtml, '/assets/[^"\s?]+\.(?:js|css)')
  if (-not ($AssetMatches | Where-Object { $_.Value.EndsWith('.js') })) {
    throw "The built dashboard has no referenced JavaScript bundle. Run npm run build."
  }
  foreach ($Asset in $AssetMatches) {
    if (-not (Test-Path (Join-Path $Root ($Asset.Value.TrimStart('/'))))) {
      throw "Missing dashboard asset $($Asset.Value). Run npm run build."
    }
  }
  if (-not $NoCaddy -and (Test-Port 8080)) {
    throw "Port 8080 is already in use. Identify and stop its owner before starting -Stable, so the correct Caddy config is loaded."
  }
  if (Test-Port 5000) {
    throw "Port 5000 is already in use. Identify and stop its owner before starting -Stable, so the intended backend is loaded."
  }
  Write-Host "[MODE] Stable: Flask serves built React; Vite is not started." -ForegroundColor Cyan
  Write-Host "[MODE] Rebuild with npm run build after frontend changes." -ForegroundColor Yellow
} else {
  Write-Host "[MODE] Development: Vite serves the React frontend." -ForegroundColor Cyan
}

# Verify upstreams before advertising Caddy/Serve. A process can start and then
# immediately exit (missing eventlet, missing npm dependencies, port conflict).
Start-AexProcess -Name "flask" -FilePath $Python -Arguments "-u server\app.py" -WorkingDirectory $Root -Port 5000
Wait-AexPort -Name "flask" -Port 5000
if (-not $Stable) {
  Start-AexProcess -Name "vite" -FilePath $Npm -Arguments "run dev -- --host 0.0.0.0" -WorkingDirectory $Root -Port 5173
  Wait-AexPort -Name "vite" -Port 5173
}

if (-not $NoCaddy) {
  $CaddyConfig = if ($Stable) { Join-Path $Root "caddy\caddyfile.stable" } else { Join-Path $Root "caddy\caddyfile" }
  Start-AexProcess -Name "caddy" -FilePath $Caddy -Arguments "run --config `"$CaddyConfig`"" -WorkingDirectory $Root -Port 8080
  Wait-AexPort -Name "caddy" -Port 8080
}

if (-not $NoClient) {
  Start-AexProcess -Name "client" -FilePath $Python -Arguments "-u client\client.py `"$ServerUrl`"" -WorkingDirectory $Root -Port 0
}

# ---------------------------------------------------------------------------
# Remote HTTPS access via Tailscale Serve.
#
# Caddy listens on :8080 over plain HTTP, so nothing answers on port 443 and
# https://<machine>.<tailnet>.ts.net cannot reach the dashboard on its own.
# `tailscale serve` terminates TLS for the magicDNS name and forwards to the
# local Caddy port. Opt-in with -Serve because it changes tailnet state and
# needs operator rights (tailscale set --operator=$env:USERNAME), and HTTPS
# certificates must be enabled for the tailnet in the admin console.
# ---------------------------------------------------------------------------
if ($Serve) {
  if (-not $NoCaddy) {
    Write-Host "[SERVE] tailscale serve --bg --https=443 http://127.0.0.1:8080" -ForegroundColor Green
    & $Tailscale serve --bg --https=443 http://127.0.0.1:8080
    if ($LASTEXITCODE -ne 0) { throw "Tailscale Serve failed (exit $LASTEXITCODE). Check Tailscale status, permissions and HTTPS settings." }
    Write-Host "Check the actual HTTPS URL and configuration with: tailscale serve status" -ForegroundColor Cyan
  } else {
    Write-Host "[SERVE] skipped: -NoCaddy was given, nothing is listening on 8080" -ForegroundColor Yellow
  }
}

Write-Host ""
if (-not $NoCaddy) { Write-Host "Open locally:     http://127.0.0.1:8080" -ForegroundColor Cyan }
if (-not $Stable) { Write-Host "Vite direct:      http://127.0.0.1:5173" -ForegroundColor Cyan }
Write-Host "Flask API:        http://127.0.0.1:5000" -ForegroundColor Cyan
if ($Serve) {
  Write-Host "Requested URL:    https://all-eyes-x-server.bittern-adelie.ts.net/" -ForegroundColor Cyan
  Write-Host "Verify the actual device name and URL with tailscale serve status." -ForegroundColor Cyan
} else {
  Write-Host "Remote access:    re-run with -Serve to publish https://<machine>.<tailnet>.ts.net" -ForegroundColor Cyan
}
Write-Host "Each component runs separately; its output is redirected to logs, not this window." -ForegroundColor Cyan
Write-Host "Follow backend: Get-Content -Path .\logs\flask.out.log -Wait" -ForegroundColor Cyan
Write-Host "Follow client:  Get-Content -Path .\logs\client.out.log -Wait" -ForegroundColor Cyan
if (-not $Stable) { Write-Host "Follow Vite:    Get-Content -Path .\logs\vite.out.log -Wait" -ForegroundColor Cyan }
Write-Host "Also inspect corresponding *.err.log files for errors." -ForegroundColor Cyan
