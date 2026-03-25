@echo off
echo 🔍 Voice Bot Performance Monitor
echo =====================================
echo.
echo Starting real-time performance monitoring...
echo Press Ctrl+C to stop
echo.
echo 📊 Monitoring logs/app.log for [PERF] entries...
echo.

REM Start Python monitoring script
python monitor_performance.py

pause
