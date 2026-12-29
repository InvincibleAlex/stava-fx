@echo off
pwsh -NoProfile -File "%~dp0toggle.ps1" On
if errorlevel 1 pause
