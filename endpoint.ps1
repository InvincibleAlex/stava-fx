#Requires -RunAsAdministrator
param([Parameter(Mandatory)][Guid]$Endpoint,[ValidateSet('Install','Remove','Update','On','Off','Check')][string]$Action='Check')
$ErrorActionPreference='Stop'
. "$PSScriptRoot\profile.ps1"
$id='{8AC5E685-2111-43F8-B79D-0B636381A222}'
$dir="$env:ProgramFiles\STAVA FX"
$target="$dir\StavaTone.dll"
$root="SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render\$($Endpoint.ToString('B'))"
$fx="HKLM:\$root\FxProperties"
$slot='{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},7'
$mode='{d3993a3f-99c2-4402-b5ec-a92a0367664b},7'
$default='{C18E2F7E-933D-4965-B7D1-1EEF228D2AF3}'
$com="HKLM:\SOFTWARE\Classes\CLSID\$id"
$apo="HKLM:\SOFTWARE\Classes\AudioEngine\AudioProcessingObjects\$id"
Start-Transcript -Path "$env:TEMP\stava-fx-$Action.log" -Force
function Set-EffectValue($name,$value,$kind){
    $handle=[Microsoft.Win32.Registry]::LocalMachine.OpenSubKey("$root\FxProperties",[Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree,[Security.AccessControl.RegistryRights]::SetValue)
    try{
        if($null -eq $value){$handle.DeleteValue($name,$false)}
        else{$handle.SetValue($name,$value,$kind)}
    }finally{$handle.Dispose()}
}
function Restart-Sound {
    try {Restart-Service Audiosrv -ErrorAction Stop}
    finally {Start-Service Audiosrv}
    Start-Sleep 2
}
function Remove-Tone {
    $old=(Get-Item $fx).GetValue($slot)
    if($old -and $old -ne $id){throw 'Endpoint now belongs to another effect'}
    if($old -eq $id){Set-EffectValue $slot $null String}
    if(((Get-Item $fx).GetValue($mode) -join ',') -eq $default){Set-EffectValue $mode $null MultiString}
    Restart-Sound
    if(Test-Path "$com\InprocServer32"){Remove-Item -LiteralPath "$com\InprocServer32"}
    if(Test-Path $com){Remove-Item -LiteralPath $com}
    if(Test-Path $apo){Remove-Item -LiteralPath $apo}
    if(Test-Path $target){Remove-Item -LiteralPath $target}
}
if(!(Test-Path $fx)){throw 'Missing endpoint'}
if($Action -eq 'Install'){
    if((Get-Item $fx).GetValueNames() | Where-Object {$_ -in @($slot,$mode)}){throw 'Occupied effect slot'}
    if((Test-Path $com) -or (Test-Path $apo) -or (Test-Path $target)){throw 'Already installed'}
    if(!(Test-Path $dir)){New-Item $dir -ItemType Directory | Out-Null}
    if((Get-Item $dir).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Invalid target'}
    reg.exe export "HKLM\$root\FxProperties" "$dir\before.reg" /y
    if($LASTEXITCODE){throw 'Backup failed'}
    $Endpoint.ToString() | Set-Content "$dir\device.txt"
    Initialize-Profile $id
    Copy-Item "$PSScriptRoot\build\StavaTone.dll" $target
    try {
        New-Item "$com\InprocServer32" -Force | Out-Null
        Set-Item "$com\InprocServer32" -Value $target
        New-ItemProperty "$com\InprocServer32" ThreadingModel -Value Both | Out-Null
        New-Item $apo | Out-Null
        $meta=@{FriendlyName='STAVA FX Tone'; Copyright='STAVA FX'; MajorVersion=1;MinorVersion=0;Flags=15;
          MinInputConnections=1;MaxInputConnections=1;MinOutputConnections=1;MaxOutputConnections=1;
          MaxInstances=-1;NumAPOInterfaces=1;APOInterface0='{FD7F2B29-24D0-4B5C-B177-592C39F9CA10}'}
        foreach($key in $meta.Keys){
            $type=if($meta[$key] -is [string]){'String'}else{'DWord'}
            New-ItemProperty $apo $key -Value $meta[$key] -PropertyType $type | Out-Null
        }
        Set-EffectValue $mode ([string[]]@($default)) MultiString
        Set-EffectValue $slot $id String
        Restart-Sound
    } catch { $reason=$_; Write-Host $_ $_.ScriptStackTrace; Remove-Tone; throw $reason }
} elseif($Action -in @('On','Off')){
    if((Get-Content "$dir\device.txt") -ne $Endpoint.ToString() -or !(Test-Path $target)){throw 'Not installed on this device'}
    $key=Get-Item $fx
    $current=$key.GetValue($slot)
    if($current -and $current -ne $id){throw 'Slot already in use'}
    if(($key.GetValue($mode) -join ',') -ne $default){throw 'Unexpected endpoint configuration'}
    if($Action -eq 'Off' -and $current -eq $id){
        Set-EffectValue $slot $null String
        Restart-Sound
    } elseif($Action -eq 'On' -and !$current){
        Set-EffectValue $slot $id String
        Restart-Sound
    }
} elseif($Action -eq 'Update'){
    if((Get-Item $fx).GetValue($slot) -ne $id -or (Get-Content "$dir\device.txt") -ne $Endpoint.ToString()){throw 'Different endpoint'}
    Initialize-Profile $id
    Copy-Item "$PSScriptRoot\build\StavaTone.dll" "$dir\new.dll" -ErrorAction Stop
    try {
        Stop-Service Audiosrv
        Start-Sleep 1
        [IO.File]::Replace("$dir\new.dll",$target,"$dir\previous.dll")
    } finally {Start-Service Audiosrv}
    Start-Sleep 2
} elseif($Action -eq 'Remove'){
    if((Get-Content "$dir\device.txt") -ne $Endpoint.ToString()){throw 'Different endpoint'}
    if(Get-Service StavaFXOutputs -ErrorAction SilentlyContinue){throw 'Remove automatic pairing first with auto-setup.ps1 -Action Remove'}
    if(Get-ChildItem "$dir\{8AC5E685-*.bin" | Where-Object {$_.BaseName -ne $id -and (Test-Path "HKLM:\SOFTWARE\Classes\CLSID\$($_.BaseName)")}){throw 'Detach secondary outputs before uninstalling the main APO'}
    Remove-Tone
}
"Service: $((Get-Service Audiosrv).Status) Slot: $((Get-Item $fx).GetValue($slot))"
Start-Sleep -Seconds 2
Get-Process audiodg -ErrorAction SilentlyContinue | ForEach-Object {"Audio PID $($_.Id) module count $($_.Modules.Count)"; $_.Modules | Where-Object ModuleName -eq StavaTone.dll | ForEach-Object FileName}
