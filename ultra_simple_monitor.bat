# Ultra Simple Performance Monitor
echo 🔍 Voice Bot Performance Monitor
echo =====================================
echo.
echo Starting real-time performance monitoring...
echo Press Ctrl+C to stop
echo.

# Ultra simple log monitoring
powershell -Command "Get-Content logs/app.log -Tail 0 | Select-String '[PERF]' | Select-Object -First 10"

pause
