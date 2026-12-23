@echo off
rem For developers: starts the installed HookNexa's own uninstall (users: Settings > Apps > Installed apps > HookNexa > Uninstall).
if exist "%LOCALAPPDATA%\HookNexa\HookNexa.exe" ( start "" "%LOCALAPPDATA%\HookNexa\HookNexa.exe" --uninstall ) else ( echo HookNexa is not installed. & pause )
