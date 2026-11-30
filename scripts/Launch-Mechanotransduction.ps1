# Launch-Mechanotransduction.ps1
# Rebuilds the Mechanotransduction Workbench app if necessary, then launches it.

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$projectDir = Split-Path -Parent $scriptDir
$csproj = Join-Path $projectDir "Mechanotransduction.Workbench.WinUI3\Mechanotransduction.Workbench.WinUI3.csproj"
$exePath = Join-Path $projectDir "Mechanotransduction.Workbench.WinUI3\bin\x64\Release\net10.0-windows10.0.26100.0\win-x64\Mechanotransduction.Workbench.WinUI3.exe"

Write-Host "=== Mechanotransduction Workbench - Build & Launch ===" -ForegroundColor Cyan

# Step 1: Build the project (incremental - only rebuilds if source changed)
Write-Host "Building project..." -ForegroundColor Yellow
$buildResult = dotnet build $csproj -c Release -p:Platform=x64 --nologo 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Error "Build failed. Output:`n$buildResult"
}
Write-Host "Build completed." -ForegroundColor Green

# Step 2: Launch the app
if (-not (Test-Path $exePath)) {
    Write-Error "Executable not found at: $exePath"
}

Write-Host "Launching app..." -ForegroundColor Yellow
Start-Process $exePath
Write-Host "App launched." -ForegroundColor Green
