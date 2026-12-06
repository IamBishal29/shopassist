# setup-tools.ps1 - installs the ShopAssist developer tools on a fresh Windows machine.
# Run from PowerShell:
#   powershell -ExecutionPolicy Bypass -File C:\Workspace\Projects\ShopAssist\setup-tools.ps1
# Windows may ask for admin approval (UAC) for some installers: click Yes.
# Safe to run again: tools that are already installed are skipped.

$ErrorActionPreference = 'Continue'
$needRestart = $false

# Claude Code and uv's Python live in ~\.local\bin: make sure it is on the user PATH.
$localBin = Join-Path $env:USERPROFILE '.local\bin'
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if (($userPath -split ';') -notcontains $localBin) {
    [Environment]::SetEnvironmentVariable('Path', ($userPath.TrimEnd(';') + ';' + $localBin), 'User')
    Write-Host "[done] Added $localBin to your user PATH" -ForegroundColor Green
}

function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'User')
}

function Install-WingetPackage([string]$Id, [string]$Name, [string]$Command = '') {
    if ($Command -and (Get-Command $Command -ErrorAction SilentlyContinue)) {
        Write-Host "[skip] $Name is already installed" -ForegroundColor DarkGray
        return
    }
    $installed = winget list --id $Id -e --accept-source-agreements 2>$null | Select-String $Id
    if ($installed) {
        Write-Host "[skip] $Name is already installed" -ForegroundColor DarkGray
        return
    }
    Write-Host "[install] $Name ..." -ForegroundColor Cyan
    winget install --id $Id -e --accept-package-agreements --accept-source-agreements
}

if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Host "winget was not found. Install 'App Installer' from the Microsoft Store, then run this script again." -ForegroundColor Red
    exit 1
}

# 1. Core tools
# Git, VS Code and Docker Desktop are already on this machine; they are checked and skipped.
Install-WingetPackage 'Git.Git'                    'Git'          'git'
Install-WingetPackage 'GitHub.cli'                 'GitHub CLI'   'gh'
Install-WingetPackage 'Microsoft.VisualStudioCode' 'VS Code'      'code'
Install-WingetPackage 'astral-sh.uv'               'uv (Python manager)' 'uv'
Install-WingetPackage 'OpenJS.NodeJS.LTS'          'Node.js LTS'  'node'
Refresh-Path

# 2. WSL 2 (needed by Docker Desktop). Skipped when Docker Desktop is already installed,
#    because its setup already enabled WSL 2.
$wslReady = [bool](Get-Command docker -ErrorAction SilentlyContinue)
if (-not $wslReady) {
    try { wsl --status *> $null; if ($LASTEXITCODE -eq 0) { $wslReady = $true } } catch {}
}
if (-not $wslReady) {
    Write-Host "[install] WSL 2 (admin approval needed) ..." -ForegroundColor Cyan
    Start-Process wsl -ArgumentList '--install --no-distribution' -Verb RunAs -Wait
    $needRestart = $true
} else {
    Write-Host "[skip] WSL is already installed" -ForegroundColor DarkGray
}

# 3. Docker Desktop
Install-WingetPackage 'Docker.DockerDesktop' 'Docker Desktop' 'docker'

# 4. Claude Code (official native installer)
if (Get-Command claude -ErrorAction SilentlyContinue) {
    Write-Host "[skip] Claude Code is already installed" -ForegroundColor DarkGray
} else {
    Write-Host "[install] Claude Code ..." -ForegroundColor Cyan
    Invoke-RestMethod https://claude.ai/install.ps1 | Invoke-Expression
}
Refresh-Path

# 5. pnpm and Python 3.12 (uv installs Python for us)
if (Get-Command npm -ErrorAction SilentlyContinue) {
    if (-not (Get-Command pnpm -ErrorAction SilentlyContinue)) {
        Write-Host "[install] pnpm ..." -ForegroundColor Cyan
        npm install -g pnpm
    } else { Write-Host "[skip] pnpm is already installed" -ForegroundColor DarkGray }
} else {
    Write-Host "[later] npm not on PATH yet: reopen PowerShell and run 'npm install -g pnpm'" -ForegroundColor Yellow
}
if (Get-Command uv -ErrorAction SilentlyContinue) {
    Write-Host "[install] Python 3.12 via uv ..." -ForegroundColor Cyan
    uv python install 3.12
} else {
    Write-Host "[later] uv not on PATH yet: reopen PowerShell and run 'uv python install 3.12'" -ForegroundColor Yellow
}

# 6. VS Code extensions
if (Get-Command code -ErrorAction SilentlyContinue) {
    $extensions = @(
        'ms-python.python', 'ms-python.vscode-pylance', 'charliermarsh.ruff',
        'dbaeumer.vscode-eslint', 'esbenp.prettier-vscode',
        'bradlc.vscode-tailwindcss', 'ms-azuretools.vscode-docker',
        'GitHub.vscode-pull-request-github'
    )
    foreach ($ext in $extensions) { code --install-extension $ext --force | Out-Null }
    Write-Host "[done] VS Code extensions" -ForegroundColor Green
}

# 7. Git defaults
if (Get-Command git -ErrorAction SilentlyContinue) {
    git config --global init.defaultBranch main
}

# 8. Summary
Write-Host ""
Write-Host "=== Versions ===" -ForegroundColor Green
foreach ($cmd in @('git --version', 'gh --version', 'uv --version', 'node -v', 'pnpm -v', 'docker --version', 'claude --version')) {
    try { $out = Invoke-Expression $cmd 2>$null | Select-Object -First 1; Write-Host ("{0,-18} {1}" -f $cmd, $out) }
    catch { Write-Host ("{0,-18} not found yet (reopen PowerShell)" -f $cmd) -ForegroundColor Yellow }
}

Write-Host ""
Write-Host "=== Next steps ===" -ForegroundColor Green
if ($needRestart) { Write-Host "1. RESTART Windows (WSL was just installed), then open Docker Desktop once." }
else { Write-Host "1. Open Docker Desktop once so the engine starts." }
Write-Host "2. Open a NEW PowerShell window and run: gh auth login"
Write-Host "3. Follow GETTING-STARTED.md from step 3."
