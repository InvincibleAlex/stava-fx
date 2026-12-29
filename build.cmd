@echo off
setlocal
cd /d "%~dp0"
call "%ProgramFiles(x86)%\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64 || exit /b 1
if not exist build mkdir build
cd build
cl /nologo /std:c++20 /EHsc /O2 /W4 /WX /LD /MT ../engine.cpp /Fe:stava.dll || exit /b 1
