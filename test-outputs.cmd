@echo off
cd /d "%~dp0"
"%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe /define:TEST /platform:x64 /r:System.ServiceProcess.dll /out:build\test-outputs.exe Outputs.cs || exit /b 1
build\test-outputs.exe
