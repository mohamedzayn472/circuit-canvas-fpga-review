@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\launch_dashboard.ps1" %*
exit /b %ERRORLEVEL%
