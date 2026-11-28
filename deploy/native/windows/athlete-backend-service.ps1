<#
.SYNOPSIS
    Athlete Management Platform - Windows Native Host Service Manager
.DESCRIPTION
    Installs, starts, stops, or checks the Athlete Management backend service natively
    on Windows using NSSM (Non-Sucking Service Manager) or Scheduled Background Tasks.
.PARAMETER Action
    Service action: install, start, stop, restart, status, remove
.EXAMPLE
    .\deploy\native\windows\athlete-backend-service.ps1 -Action install
    .\deploy\native\windows\athlete-backend-service.ps1 -Action start
    .\deploy\native\windows\athlete-backend-service.ps1 -Action status
#>
[CmdletBinding()]
param(
    [ValidateSet("install", "start", "stop", "restart", "status", "remove")]
    [string]$Action = "status"
)

$ServiceName = "AthleteManagementBackend"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = (Resolve-Path (Join-Path $ScriptDir "..\..\..")).Path
$PythonExe = Join-Path $ProjectRoot "backend\.venv\Scripts\python.exe"
$LauncherScript = Join-Path $ProjectRoot "scripts\run_production_backend.py"

Write-Host "Project Root : $ProjectRoot" -ForegroundColor Cyan
Write-Host "Python Path  : $PythonExe" -ForegroundColor Cyan
Write-Host "Action       : $Action" -ForegroundColor Cyan

switch ($Action) {
    "status" {
        $service = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
        if ($service) {
            Write-Host "Service '$ServiceName' status: $($service.Status)" -ForegroundColor Green
        } else {
            Write-Host "Service '$ServiceName' is not currently installed." -ForegroundColor Yellow
        }
    }
    "install" {
        $nssm = Get-Command nssm -ErrorAction SilentlyContinue
        if ($nssm) {
            Write-Host "Installing service via NSSM..." -ForegroundColor Cyan
            & nssm install $ServiceName $PythonExe $LauncherScript
            & nssm set $ServiceName AppDirectory $ProjectRoot
            & nssm set $ServiceName AppParameters "$LauncherScript --host 0.0.0.0 --port 8000 --workers 4"
            & nssm set $ServiceName Description "Athlete Management Platform Production Backend"
            & nssm set $ServiceName Start SERVICE_AUTO_START
            Write-Host "Service '$ServiceName' successfully installed via NSSM." -ForegroundColor Green
        } else {
            Write-Host "NSSM is not installed in PATH. Creating Windows Scheduled Task as native daemon fallback..." -ForegroundColor Yellow
            $taskAction = New-ScheduledTaskAction -Execute $PythonExe -Argument "$LauncherScript --host 0.0.0.0 --port 8000 --workers 4" -WorkingDirectory $ProjectRoot
            $taskTrigger = New-ScheduledTaskTrigger -AtStartup
            $taskPrincipal = New-ScheduledTaskPrincipal -UserId "NT AUTHORITY\SYSTEM" -LogonType ServiceAccount -RunLevel Highest
            Register-ScheduledTask -TaskName $ServiceName -Action $taskAction -Trigger $taskTrigger -Principal $taskPrincipal -Force
            Write-Host "Scheduled background task '$ServiceName' registered to run at startup." -ForegroundColor Green
        }
    }
    "start" {
        $service = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
        if ($service) {
            Start-Service -Name $ServiceName
            Write-Host "Service '$ServiceName' started." -ForegroundColor Green
        } else {
            Start-ScheduledTask -TaskName $ServiceName
            Write-Host "Scheduled task '$ServiceName' triggered." -ForegroundColor Green
        }
    }
    "stop" {
        $service = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
        if ($service) {
            Stop-Service -Name $ServiceName
            Write-Host "Service '$ServiceName' stopped." -ForegroundColor Yellow
        } else {
            Stop-ScheduledTask -TaskName $ServiceName
            Write-Host "Scheduled task '$ServiceName' stopped." -ForegroundColor Yellow
        }
    }
    "restart" {
        $service = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
        if ($service) {
            Restart-Service -Name $ServiceName
            Write-Host "Service '$ServiceName' restarted." -ForegroundColor Green
        } else {
            Stop-ScheduledTask -TaskName $ServiceName -ErrorAction SilentlyContinue
            Start-ScheduledTask -TaskName $ServiceName
            Write-Host "Scheduled task '$ServiceName' restarted." -ForegroundColor Green
        }
    }
    "remove" {
        $nssm = Get-Command nssm -ErrorAction SilentlyContinue
        if ($nssm) {
            & nssm stop $ServiceName
            & nssm remove $ServiceName confirm
        } else {
            Unregister-ScheduledTask -TaskName $ServiceName -Confirm:$false -ErrorAction SilentlyContinue
        }
        Write-Host "Service '$ServiceName' removed." -ForegroundColor Green
    }
}
