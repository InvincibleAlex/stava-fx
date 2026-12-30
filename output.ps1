#Requires -RunAsAdministrator
param([Parameter(Mandatory)][Guid]$Endpoint,[ValidateSet('Attach','Detach')][string]$Action='Attach')
$ErrorActionPreference='Stop'
if(Get-Service StavaFXOutputs -ErrorAction SilentlyContinue){throw 'Automatic pairing is installed. Use the tray switch in Per device mode.'}
. "$PSScriptRoot\profile.ps1"
$dir="$env:ProgramFiles\STAVA FX"
$target="$dir\StavaTone.dll"
$primary='{8AC5E685-2111-43F8-B79D-0B636381A222}'
$id='{8AC5E685'+$Endpoint.ToString('B').Substring(9).ToUpper()
if($id -eq $primary -or !(Test-Path $target)){throw 'Invalid target'}
$root="SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render\$($Endpoint.ToString('B'))\FxProperties"
$slot='{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},7'
$mode='{d3993a3f-99c2-4402-b5ec-a92a0367664b},7'
$default='{C18E2F7E-933D-4965-B7D1-1EEF228D2AF3}'
$com="HKLM:\SOFTWARE\Classes\CLSID\$id"
$apo="HKLM:\SOFTWARE\Classes\AudioEngine\AudioProcessingObjects\$id"
$fx=[Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($root,[Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree,[Security.AccessControl.RegistryRights]'ReadKey,SetValue')
if(!$fx){throw 'Missing endpoint'}
function Clear-Profile {
    if($fx.GetValue($slot) -eq $id){$fx.DeleteValue($slot)}
    if(($fx.GetValue($mode) -join ',') -eq $default){$fx.DeleteValue($mode)}
    foreach($path in "$com\InprocServer32",$com,$apo){if(Test-Path $path){Remove-Item -LiteralPath $path}}
}
try{
    if($Action -eq 'Attach'){
        if($fx.GetValue($slot) -or $fx.GetValue($mode) -or $fx.GetValue($slot.Replace(',7',',15')) -or (Test-Path $com) -or (Test-Path $apo)){throw 'Slot in use'}
        Initialize-Profile $id
        reg.exe export "HKLM\$root" "$dir\$Endpoint.reg" /y
        if($LASTEXITCODE){throw 'Backup failed'}
        try{
            New-Item "$com\InprocServer32" -Force | Out-Null
            Set-Item "$com\InprocServer32" -Value $target
            New-ItemProperty "$com\InprocServer32" ThreadingModel -Value Both | Out-Null
            Copy-Item -LiteralPath "HKLM:\SOFTWARE\Classes\AudioEngine\AudioProcessingObjects\$primary" -Destination $apo
            $fx.SetValue($mode,[string[]]@($default),'MultiString')
            $fx.SetValue($slot,$id,'String')
        }catch{Clear-Profile;throw}
    }else{
        if($fx.GetValue($slot) -ne $id){throw 'Different registration'}
        Clear-Profile
    }
}finally{$fx.Dispose()}
try{Restart-Service Audiosrv}finally{Start-Service Audiosrv}
