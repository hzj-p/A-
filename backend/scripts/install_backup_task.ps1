# 注册每日数据库备份任务（需要管理员 PowerShell）
$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$cmdPath = Join-Path $scriptDir "run_backup.cmd"
$taskName = "AStockBackup"

if (-not (Test-Path $cmdPath)) {
    throw "找不到 $cmdPath"
}

$action = New-ScheduledTaskAction -Execute $cmdPath
$trigger = New-ScheduledTaskTrigger -Daily -At 2:00am
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10)

Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "A股研究助手每日数据库备份" `
    -RunLevel Highest `
    -Force | Out-Null

Write-Host "已注册计划任务：$taskName（每天 02:00）"
Write-Host "可运行：Start-ScheduledTask -TaskName $taskName"
Write-Host "或删除：Unregister-ScheduledTask -TaskName $taskName -Confirm:`$false"
