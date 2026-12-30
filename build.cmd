@echo off
setlocal
cd /d "%~dp0"
for /f "tokens=*" %%i in ('"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath') do set "VSROOT=%%i"
call "%VSROOT%\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64 || exit /b 1
if not exist build mkdir build
cd build
cl /nologo /std:c++20 /EHsc /O2 /W4 /WX /LD /MT ../engine.cpp /Fe:stava.dll || exit /b 1
cl /nologo /std:c++20 /EHsc /O2 /W4 /WX /LD /MT ../apo.cpp AudioBaseProcessingObjectV140.lib audiomediatypecrt.lib ole32.lib uuid.lib /Fe:StavaTone.dll /link /NODEFAULTLIB:atls.lib /EXPORT:DllCanUnloadNow,PRIVATE /EXPORT:DllGetClassObject,PRIVATE || exit /b 1


cl /nologo /std:c++20 /EHsc /O2 /MT ../probe.cpp audiomediatypecrt.lib ole32.lib uuid.lib /Fe:probe.exe /link /NODEFAULTLIB:atls.lib || exit /b 1

cl /nologo /std:c++20 /EHsc /O2 /MT /LD ../match.cpp mmdevapi.lib ole32.lib uuid.lib /Fe:AppMatch.dll || exit /b 1
cl /nologo /std:c++20 /EHsc /O2 /MT ../measure.cpp mmdevapi.lib ole32.lib uuid.lib /Fe:measure.exe || exit /b 1



"%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe /platform:x64 /optimize+ /r:System.ServiceProcess.dll /out:StavaOutputs.exe ..\Outputs.cs || exit /b 1

