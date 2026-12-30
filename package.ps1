param([switch]$ReuseBuild)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$py='.venv\Scripts\python.exe'
if(!$ReuseBuild){
    .\build.cmd
    if($LASTEXITCODE){throw 'Native build failed'}
    .\test-outputs.cmd
    if($LASTEXITCODE){throw 'Output tests failed'}
    & $py test_ui.py
    if($LASTEXITCODE){throw 'UI tests failed'}
    & $py -c "import tray; app=tray.QApplication([]); assert tray.icon().pixmap(64,64).save('build/tray.ico')"
    if($LASTEXITCODE){throw 'Icon generation failed'}
    & $py -m PyInstaller --clean --noconfirm --windowed --name StavaFX --icon build/tray.ico --add-data "icons:icons" --add-binary "build/AppMatch.dll:build" --collect-submodules comtypes tray.py
    if($LASTEXITCODE){throw 'Packaging failed'}
}
$test=Start-Process .\dist\StavaFX\StavaFX.exe -ArgumentList '--self-test' -WindowStyle Hidden -PassThru
if(!$test.WaitForExit(30000) -or $test.ExitCode){throw 'Frozen app failed'}
$licenses="dist\StavaFX\licenses"
New-Item $licenses -ItemType Directory -Force | Out-Null
Get-ChildItem .venv\Lib\site-packages\*.dist-info | Where-Object Name -Match '^(pyqt6|pycaw|psutil|comtypes|pyinstaller-)' | ForEach-Object {
    $sub=New-Item "$licenses\$($_.Name)" -ItemType Directory -Force
    Get-ChildItem $_.FullName -Filter 'LICENSE*' | Copy-Item -Destination $sub.FullName -Recurse -Force
}
$pythonLicense=& $py -c "import sys,pathlib;print(pathlib.Path(sys.base_prefix)/'LICENSE.txt')"
if(Test-Path $pythonLicense){Copy-Item $pythonLicense "$licenses\Python.txt"}
makensis /V2 installer.nsi
if($LASTEXITCODE){throw 'NSIS failed'}
$sum=(Get-FileHash dist\STAVA-FX-Setup.exe).Hash
"$sum  STAVA-FX-Setup.exe" | Set-Content dist\SHA256SUMS.txt -Encoding ascii
