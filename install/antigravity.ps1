# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
$ErrorActionPreference = "Stop"
$Repo = if ($env:CUTTOEDIT_REPO) { $env:CUTTOEDIT_REPO } else { "git+https://github.com/prashdev/Cut.To.Edit" }
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
Write-Host "==> Cut To Edit for Antigravity"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
  Write-Host "==> Installing uv (Python package runner)"
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}

Write-Host "==> Installing the newest Cut To Edit (first time also downloads models, ~700 MB)"
uv tool install --python 3.12 --force --refresh $Repo | Out-Null
if ($LASTEXITCODE) { throw "Could not install Cut To Edit" }
$Exe = Join-Path (uv tool dir --bin) "cuttoedit.exe"
& $Exe setup
if ($LASTEXITCODE) { throw "Model setup failed" }

Write-Host "==> Connecting it to Antigravity"
& $Exe setup-antigravity --program $Exe

if ($LASTEXITCODE) { throw "Antigravity setup failed" }
