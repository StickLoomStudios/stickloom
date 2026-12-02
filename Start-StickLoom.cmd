@echo off
setlocal
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0install\Setup.ps1" %*
set "STICKLOOM_EXIT=%ERRORLEVEL%"
if not "%STICKLOOM_EXIT%"=="0" if "%~1"=="" pause
exit /b %STICKLOOM_EXIT%
