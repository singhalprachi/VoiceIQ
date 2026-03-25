# Simple Performance Monitor
echo 🔍 Voice Bot Performance Monitor
echo =====================================
echo.
echo 📊 Monitoring logs/app.log for [PERF] entries...
echo.

# Simple real-time log monitoring
powershell -Command "Get-Content logs/app.log -Tail 0 -Wait | Select-String '[PERF]'"
