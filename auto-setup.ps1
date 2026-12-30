#Requires -RunAsAdministrator
param([ValidateSet("Install","Remove")][string]$Action="Install")
$ErrorActionPreference="Stop"
$dir=Join-Path $env:ProgramFiles "STAVA FX"
$target=Join-Path $dir "StavaTone.dll"
$exe=Join-Path $dir "StavaOutputs.exe"
$service='StavaFXOutputs'
$backup=Join-Path $dir 'before-auto.dll'
if(!(Test-Path $target) -or ((Get-Item $dir).Attributes -band [IO.FileAttributes]::ReparsePoint)){
    throw "Install the primary STAVA FX endpoint first"
}
Start-Transcript -Path "$dir\auto-setup.log" -Force
$existing=Get-Service $service -ErrorAction SilentlyContinue
if($existing){
    if((Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Services\$service").ImagePath -ne ('"'+$exe+'"')){throw "Unexpected service path"}
    Stop-Service $service
}
if($Action -eq 'Install'){
    . "$PSScriptRoot\profile.ps1"
    if(!(Test-Path "$dir\global.bin")){
        $primary="$dir\{8AC5E685-2111-43F8-B79D-0B636381A222}.bin"
        if((Get-Item $primary).Length -ne 4096){throw 'Missing primary profile'}
        [IO.File]::WriteAllBytes("$dir\global.bin",[IO.File]::ReadAllBytes($primary))
    }
    Initialize-Profile 'global'
    [IO.File]::WriteAllText("$dir\owner.sid",[Security.Principal.WindowsIdentity]::GetCurrent().User.Value)
    if(Test-Path $exe){Copy-Item $exe "$dir\previous-outputs.exe" -Force}
    Copy-Item "$PSScriptRoot\build\StavaOutputs.exe" $exe -Force
    Copy-Item "$PSScriptRoot\build\StavaTone.dll" "$dir\upgrade.dll" -Force
    if(!(Test-Path $backup)){Copy-Item $target $backup}
    if(!$existing){
        New-Service -Name $service -BinaryPathName ('"'+$exe+'"') -DisplayName 'STAVA FX Output Manager' -StartupType Manual -Description 'Adds STAVA FX to new compatible playback devices. Keeps existing endpoint effects.' | Out-Null
    }
}
try {
    Stop-Service Audiosrv
    Start-Sleep -Milliseconds 900
    if($Action -eq 'Install'){
        [IO.File]::Replace("$dir\upgrade.dll",$target,"$dir\previous.dll")
        & $exe --scan
        if($LASTEXITCODE){throw 'Initial scan failed'}
        Start-Service $service
    }else{
        & $exe --restore
        if($LASTEXITCODE){throw 'Could not restore effects'}
        if(Test-Path $backup){Copy-Item $backup $target -Force}
    }
} catch {
    if($Action -eq 'Install' -and !$existing){
        & $exe --restore
        Copy-Item $backup $target -Force
        sc.exe delete $service
    }
    throw
} finally {
    Start-Service Audiosrv
}
if($Action -eq 'Install'){
    Set-Service $service -StartupType Automatic
    Start-Service $service
    Get-Service $service,Audiosrv
}else{
    if($existing){sc.exe delete $service}
    Remove-Item -LiteralPath $exe
}
Stop-Transcript
