$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
.\build.cmd
if ($LASTEXITCODE) { exit 1 }
uv run --isolated --python 3.12 --with-requirements ..\stava-player\requirements.txt python compare.py
exit $LASTEXITCODE
