#Requires -RunAsAdministrator
param([ValidateSet("Install","Remove")]$Action="Install")
$ErrorActionPreference="Stop"
$dir=Join-Path $env:ProgramFiles "STAVA FX"
if((Get-Item $dir).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Invalid target'}
$target="$dir\StavaTone.dll"
$id='{8AC5E685-2111-43F8-B79D-0B636381A222}'
$com="HKLM:\SOFTWARE\Classes\CLSID\$id"
$apo="HKLM:\SOFTWARE\Classes\AudioEngine\AudioProcessingObjects\$id"
$marker="$dir\managed-install"
function Clear-Package {
    if(Test-Path "$com\InprocServer32"){Remove-Item -LiteralPath "$com\InprocServer32"}
    if(Test-Path $com){Remove-Item -LiteralPath $com}
    if(Test-Path $apo){Remove-Item -LiteralPath $apo}
    foreach($name in 'StavaTone.dll','StavaOutputs.exe','before-auto.dll','previous.dll','previous-outputs.exe','upgrade.dll','device.txt','owner.sid','global.bin',"$id.bin",'auto-setup.log','outputs.log','managed-install'){
        $path=Join-Path $dir $name
        if(Test-Path $path){Remove-Item -LiteralPath $path}
    }
    Get-ChildItem -LiteralPath $dir -Filter '{8AC5E685-*.bin' -File | Remove-Item
}
if($Action -eq 'Remove'){
    if(!(Test-Path $marker)){throw 'Not a packaged installation'}
    if(Get-Service StavaFXOutputs -ErrorAction SilentlyContinue){
        & "$PSScriptRoot\auto-setup.ps1" -Action Remove
    }
    Clear-Package
    return
}
if((Test-Path $target) -or (Test-Path $com) -or (Test-Path $apo) -or (Get-Service StavaFXOutputs -ErrorAction SilentlyContinue)){
    throw 'Existing installation detected'
}
# Use the primary class only as a template. The service journals every output.
try {
    [Guid]::Empty.ToString() | Set-Content "$dir\device.txt" -Encoding ASCII
    [IO.File]::WriteAllBytes("$dir\$id.bin",[byte[]]::new(4096))
    Copy-Item "$PSScriptRoot\build\StavaTone.dll" $target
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
    Set-Content $marker '1'
    & "$PSScriptRoot\auto-setup.ps1"
} catch {
    if(!(Get-Service StavaFXOutputs -ErrorAction SilentlyContinue)){Clear-Package}
    throw
}
