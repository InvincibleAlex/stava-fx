param([Parameter(Mandatory)][ValidateSet('On','Off')][string]$Action)
$ErrorActionPreference='Stop'
$device=[Guid](Get-Content "$env:ProgramFiles\STAVA FX\device.txt")
$arg="-NoProfile -ExecutionPolicy RemoteSigned -File `"$PSScriptRoot\endpoint.ps1`" -Endpoint $device -Action $Action"
$p=Start-Process -FilePath "$PSHOME\powershell.exe" -Verb RunAs -ArgumentList $arg -PassThru -Wait -WindowStyle Hidden
if($p.ExitCode){throw "STAVA FX $Action failed. Check $env:TEMP\stava-fx-$Action.log"}
