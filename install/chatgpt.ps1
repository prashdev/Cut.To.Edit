# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
# Cut To Edit for ChatGPT (Windows, PowerShell).
# Installs Cut To Edit (first time only), then starts it with a private HTTPS address you paste into ChatGPT.
#   irm https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/chatgpt.ps1 | iex
$ErrorActionPreference = "Stop"
$Repo = if ($env:CUTTOEDIT_REPO) { $env:CUTTOEDIT_REPO } else { "git+https://github.com/prashdev/Cut.To.Edit" }
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
Write-Host "==> Cut To Edit for ChatGPT"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
  Write-Host "==> Installing uv (Python package runner)"
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
}

if (-not (Get-Command cuttoedit -ErrorAction SilentlyContinue) -or $env:CUTTOEDIT_UPDATE -eq "1") {
  Write-Host "==> Installing Cut To Edit and downloading models (one time, ~700 MB)"
  uv tool install --python 3.12 --force $Repo | Out-Null
  $ToolPy = Join-Path (uv tool dir) "cuttoedit\Scripts\python.exe"
  & $ToolPy -c "from cuttoedit import env; print(env.setup())"
}

# A double-click launcher for next time.
$Launcher = Join-Path ([Environment]::GetFolderPath("Desktop")) "Cut To Edit for ChatGPT.bat"
Set-Content -Encoding ASCII $Launcher "@echo off`r`nset PATH=%USERPROFILE%\.local\bin;%PATH%`r`ncuttoedit chatgpt`r`npause"
Write-Host "==> Next time, just double-click 'Cut To Edit for ChatGPT' on your Desktop"

cuttoedit chatgpt
