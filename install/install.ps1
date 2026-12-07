# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
# Cut To Edit installer for Windows (PowerShell).
#   irm https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/install.ps1 | iex
$ErrorActionPreference = "Stop"
$Repo = if ($env:CUTTOEDIT_REPO) { $env:CUTTOEDIT_REPO } else { "git+https://github.com/prashdev/Cut.To.Edit" }
Write-Host "==> Cut To Edit installer"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
  Write-Host "==> Installing uv (Python package runner)"
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}
$Uvx = (Get-Command uvx).Source
$EaArgs = @("--python", "3.12", "--from", $Repo, "cuttoedit")

Write-Host "==> Pre-installing and downloading models (one time, ~500 MB)"
uv tool install --python 3.12 --force $Repo | Out-Null
$ToolPy = Join-Path (uv tool dir) "cuttoedit\Scripts\python.exe"
& $ToolPy -c "from cuttoedit import env; print(env.setup())"

if (Get-Command claude -ErrorAction SilentlyContinue) {
  Write-Host "==> Claude Code"
  claude mcp remove cuttoedit -s user 2>$null
  claude mcp add cuttoedit -s user -- $Uvx @EaArgs
}

$DesktopCfg = Join-Path $env:APPDATA "Claude\claude_desktop_config.json"
if (Test-Path (Split-Path $DesktopCfg)) {
  Write-Host "==> Claude Desktop ($DesktopCfg)"
  $cfg = if ((Test-Path $DesktopCfg) -and (Get-Item $DesktopCfg).Length -gt 0) { Get-Content $DesktopCfg -Raw | ConvertFrom-Json } else { [pscustomobject]@{} }
  if (-not $cfg.mcpServers) { $cfg | Add-Member -NotePropertyName mcpServers -NotePropertyValue ([pscustomobject]@{}) }
  $cfg.mcpServers | Add-Member -Force -NotePropertyName cuttoedit -NotePropertyValue ([pscustomobject]@{ command = $Uvx; args = $EaArgs })
  $cfg | ConvertTo-Json -Depth 10 | Set-Content -Encoding UTF8 $DesktopCfg
}

$CodexDir = Join-Path $env:USERPROFILE ".codex"
if ((Test-Path $CodexDir) -or (Get-Command codex -ErrorAction SilentlyContinue)) {
  Write-Host "==> Codex ($CodexDir\config.toml)"
  New-Item -ItemType Directory -Force $CodexDir | Out-Null
  $CodexCfg = Join-Path $CodexDir "config.toml"
  if (-not (Test-Path $CodexCfg) -or -not (Select-String -Path $CodexCfg -Pattern "^\[mcp_servers.cuttoedit\]" -Quiet)) {
    $u = $Uvx -replace '\\', '\\'
    Add-Content $CodexCfg "`n[mcp_servers.cuttoedit]`ncommand = `"$u`"`nargs = [`"--python`", `"3.12`", `"--from`", `"$Repo`", `"cuttoedit`"]`nstartup_timeout_sec = 60`ntool_timeout_sec = 600"
  }
}
Write-Host "==> Done. Restart your AI app, then say: `"Edit C:\Users\me\Videos\myclip.mp4 with Cut To Edit`""
