# Windows one-click bootstrap for yt2douyin-skill
# Installs official douyin-open-cli from ByteDance's official CDN (never bundled)
# and Python media dependencies.

$ErrorActionPreference = "Stop"

Write-Host "[1/2] Installing official douyin-open-cli from ByteDance CDN..." -ForegroundColor Cyan
$installer = Join-Path $env:TEMP "douyin-open-cli-install.ps1"
Invoke-WebRequest -UseBasicParsing `
  "https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.ps1" `
  -OutFile $installer
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installer -AddToPath

Write-Host "[2/2] Installing Python dependencies..." -ForegroundColor Cyan
$repoRoot = Split-Path -Parent $PSScriptRoot
python -m pip install -r (Join-Path $repoRoot "requirements.txt")

Write-Host "Setup complete! Run: douyin-open-cli auth login --begin" -ForegroundColor Green
