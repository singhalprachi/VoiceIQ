@echo off
echo 🔍 Voice Bot Performance Monitor
echo =====================================
echo.
echo Starting PowerShell performance monitor...
echo Press Ctrl+C to stop
echo.

powershell -ExecutionPolicy Bypass -File simple_monitor.ps1

pause
