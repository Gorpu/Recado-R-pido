@echo off
setlocal
rem A politica se aplica apenas ao processo filho, inclusive em caminhos UNC.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0build.ps1" %*
exit /b %errorlevel%
