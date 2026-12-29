@echo off
pwsh -NoProfile -File "%~dp0toggle.ps1" Off
if errorlevel 1 pause
