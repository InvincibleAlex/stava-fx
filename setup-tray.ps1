$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
if(!(Test-Path .venv\Scripts\pythonw.exe)){
    uv venv --python 3.12
    if($LASTEXITCODE){throw 'Python environment failed'}
}
uv pip install -r requirements.txt
if($LASTEXITCODE){throw 'Dependency setup failed'}
.\.venv\Scripts\python.exe -c "import tray; app=tray.QApplication([]); assert tray.icon().pixmap(64,64).save('build/tray.ico')"
if($LASTEXITCODE){throw 'Icon generation failed'}
$menu=[Environment]::GetFolderPath('Programs')
$link=(New-Object -ComObject WScript.Shell).CreateShortcut("$menu\STAVA FX.lnk")
$link.TargetPath="$PWD\.venv\Scripts\pythonw.exe"
$link.Arguments="`"$PWD\tray.py`""
$link.WorkingDirectory="$PWD"
$link.IconLocation="$PWD\build\tray.ico"
$link.Save()
