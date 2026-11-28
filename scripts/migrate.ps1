<#
.SYNOPSIS
    Athlete Management Platform - Native Database Migration Runner (PowerShell)
.DESCRIPTION
    Runs database pre-flight checks and Alembic migrations using the local Python venv.
.PARAMETER Action
    Migration action: upgrade (default), check, current, heads, downgrade
.PARAMETER Revision
    Target revision for upgrade or downgrade
.PARAMETER DryRun
    Emits SQL statements without applying changes to the database
.EXAMPLE
    .\scripts\migrate.ps1 -Action check
    .\scripts\migrate.ps1 -Action upgrade
    .\scripts\migrate.ps1 -DryRun
#>
[CmdletBinding()]
param(
    [ValidateSet("upgrade", "check", "current", "heads", "downgrade")]
    [string]$Action = "upgrade",

    [string]$Revision,

    [switch]$DryRun,

    [switch]$SkipPreflight
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$PythonExe = Join-Path $ProjectRoot "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment python not found at $PythonExe. Please initialize backend/.venv first."
    exit 1
}

$MigrateScript = Join-Path $ScriptDir "migrate.py"
$ArgsList = @($MigrateScript)

switch ($Action) {
    "check" { $ArgsList += "--check" }
    "current" { $ArgsList += "--current" }
    "heads" { $ArgsList += "--heads" }
    "downgrade" {
        if (-not $Revision) {
            Write-Error "Revision parameter is required for downgrade action."
            exit 1
        }
        $ArgsList += @("--downgrade", $Revision)
    }
    "upgrade" {
        if ($Revision) {
            $ArgsList += @("--upgrade", $Revision)
        } else {
            $ArgsList += "--upgrade"
        }
    }
}

if ($DryRun) {
    $ArgsList += "--dry-run"
}

if ($SkipPreflight) {
    $ArgsList += "--skip-preflight"
}

Write-Host "Running native migration runner: $PythonExe $($ArgsList -join ' ')" -ForegroundColor Cyan
& $PythonExe $ArgsList
exit $LASTEXITCODE
