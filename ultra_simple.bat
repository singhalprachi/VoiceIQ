# Ultra Simple Monitor - Just show last few PERF lines
echo 🔍 Voice Bot Performance Monitor
echo =====================================
echo.
echo Showing last 10 performance entries...
echo.

if exist logs\app.log (
    findstr "[PERF]" logs\app.log | more +10
) else (
    echo ❌ Log file not found: logs\app.log
    echo 💡 Make sure voice bot is running
    echo.
    echo 🚀 To start voice bot: uvicorn main:app --reload --port 8000
)

echo.
pause
