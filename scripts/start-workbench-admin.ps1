# start-workbench-admin.ps1
# Starts the Mechanotransduction Workbench backend elevated (as Administrator).
#
# Why: MCC's own .env file can live under another Windows user's profile
# (on Alex's machine MCC runs as ADMIN_malex, so the file is under
# C:\Users\ADMIN_malex\...). A workbench running as the standard user
# cannot read it — Windows reports the file as found but not readable
# (see mcc_env_blocked in /api/model/config). Running elevated makes the
# same candidate search in core/config.py succeed.
#
# This launcher is opt-in: the normal, unelevated start is unchanged.
# Elevation happens only through the standard Windows UAC prompt — if
# this script is not already elevated, it relaunches itself with
# Start-Process -Verb RunAs (which shows the UAC prompt) and the
# unelevated instance exits. There is no silent elevation.
#
# Any extra arguments are passed through to uvicorn, e.g.:
#   .\scripts\start-workbench-admin.ps1 --reload --port 8001

[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $WorkbenchArgs
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$projectDir = Split-Path -Parent $scriptDir

# Step 1: If not elevated, relaunch elevated via the UAC prompt and exit.
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
$isAdmin = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "This launcher needs Administrator rights so the workbench can" -ForegroundColor Yellow
    Write-Host "read MCC's settings file under the ADMIN_malex profile." -ForegroundColor Yellow
    Write-Host "Relaunching elevated — approve the Windows UAC prompt to continue..." -ForegroundColor Yellow

    $scriptPath = $MyInvocation.MyCommand.Definition
    $argList = "-NoProfile -ExecutionPolicy Bypass -File `"$scriptPath`""
    if ($WorkbenchArgs) {
        $quoted = $WorkbenchArgs | ForEach-Object { "`"$_`"" }
        $argList = "$argList $($quoted -join ' ')"
    }
    Start-Process powershell -Verb RunAs -ArgumentList $argList
    exit
}

# Step 2: Elevated — start the backend the canonical way (README/CLAUDE.md),
# from the project root, passing through any extra arguments.
Write-Host "=== Mechanotransduction Workbench (Administrator) ===" -ForegroundColor Cyan
Set-Location $projectDir
uv run uvicorn mechanotransduction_workbench.interface.main:app --host 127.0.0.1 --port 8000 @WorkbenchArgs
