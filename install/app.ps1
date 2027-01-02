# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
# Cut To Edit prompt box (test version) for Windows. One line for the first time and for updates; afterwards use the shortcut on the Desktop.
#   irm https://raw.githubusercontent.com/prashdev/Cut.To.Edit/prompt-box-prototype/install/app.ps1 | iex
# Needs no Git and no Python. It runs beside an installed Cut To Edit and does not change it.
$ErrorActionPreference = "Stop"
$From = if ($env:CUTTOEDIT_APP_FROM) { $env:CUTTOEDIT_APP_FROM } else { "https://github.com/prashdev/Cut.To.Edit/archive/refs/heads/prompt-box-prototype.zip" }
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
Write-Host "==> Cut To Edit prompt box (test version)"

if (-not (Get-Command uvx -ErrorAction SilentlyContinue)) {
  Write-Host "==> Installing uv, the program that starts Cut To Edit"
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  if (-not (Get-Command uvx -ErrorAction SilentlyContinue)) { throw "uv could not be installed. Check your internet connection, then run this line again." }
}

Write-Host "==> Getting Cut To Edit. The first time takes 5 to 20 minutes (about 1 GB, 3 GB on your disk). Please keep this window open."
uvx --python 3.12 --refresh-package cut-to-edit --from $From cuttoedit setup
if ($LASTEXITCODE) { throw "Setup did not finish. Check your internet connection, then run this line again. It continues where it stopped." }

if (-not $env:CUTTOEDIT_NO_SHORTCUT) {
  $Shortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "Cut To Edit (test).bat"
  Set-Content -Encoding ASCII $Shortcut "@echo off`r`ntitle Cut To Edit - keep this window open while you edit`r`nset PATH=%USERPROFILE%\.local\bin;%PATH%`r`nuvx --python 3.12 --from $From cuttoedit app`r`npause"
  Write-Host "==> Next time, double-click 'Cut To Edit (test)' on your Desktop"
}
uvx --python 3.12 --from $From cuttoedit app
