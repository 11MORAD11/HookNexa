@echo off
rem Builds dist\HookNexa-Setup.exe from the source and opens it (most people download HookNexa-Setup.exe from Releases instead).
rem Double-click this file in the scripts folder of the source; it needs nothing but Windows.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build.ps1"
if errorlevel 1 ( pause & exit /b 1 )
start "" "%~dp0..\dist\HookNexa-Setup.exe"
