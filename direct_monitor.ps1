# Direct PowerShell Performance Monitor
Write-Host "🔍 Voice Bot Performance Monitor" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Green
Write-Host ""
Write-Host "Starting real-time performance monitoring..." -ForegroundColor Yellow
Write-Host "Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host ""

# Direct log monitoring
Get-Content logs/app.log -Tail 0 | Select-String "[PERF]" | Select-Object -First 10 | ForEach-Object {
    Write-Host "🔍 $_" -ForegroundColor Cyan
}

Write-Host ""
Write-Host "Press Ctrl+C to stop monitoring..." -ForegroundColor Gray
Read-Host "Press any key to continue..."
