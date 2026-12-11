# 注册常驻数据流开机任务（需要管理员 PowerShell）
# 用法：右键“以管理员身份运行 PowerShell”，执行本脚本

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$cmdPath = Join-Path $scriptDir "run_data_flow.cmd"
$taskName = "AStockDataFlow"

if (-not (Test-Path $cmdPath)) {
    throw "找不到 $cmdPath"
}

$action = New-ScheduledTaskAction -Execute $cmdPath
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "A股研究助手常驻数据流：盘中快照、日终快照、公告和财务" `
    -RunLevel Highest `
    -Force | Out-Null

Write-Host "已注册计划任务：$taskName"
Write-Host "可运行：Start-ScheduledTask -TaskName $taskName"
Write-Host "查看日志：Get-Content .\data_flow.log -Tail 50"
Write-Host "或删除：Unregister-ScheduledTask -TaskName $taskName -Confirm:`$false"
