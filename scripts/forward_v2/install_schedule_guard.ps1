[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$name = 'Ullebets V2 GitHub schedule guard'
$directory = Join-Path $env:LOCALAPPDATA 'Ullebets\schedule-guard'
$python = (Get-Command pythonw.exe -CommandType Application).Source
$gh = (Get-Command gh.exe -CommandType Application).Source
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$script = Join-Path $directory 'guard_schedules.py'
$log = Join-Path $directory 'checks.log'
$existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($existing -and $existing.Actions.Arguments -notlike "*$script*") {
    throw 'Task name is already in use by another program.'
}
New-Item -ItemType Directory -Force -Path $directory | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'guard_schedules.py') -Destination $script
$action = New-ScheduledTaskAction -Execute $python -WorkingDirectory $directory -Argument (
    '-I "{0}" --gh "{1}" --log "{2}" --apply' -f $script, $gh, $log
)
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 10)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force
