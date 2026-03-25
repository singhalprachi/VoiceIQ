# Simple Performance Monitor - PowerShell Version
Write-Host "🔍 Voice Bot Performance Monitor" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Green
Write-Host ""
Write-Host "Starting real-time performance monitoring..." -ForegroundColor Yellow
Write-Host "Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host ""

# Check if log file exists
$logFile = "logs/app.log"
if (-not (Test-Path $logFile)) {
    Write-Host "❌ Log file not found: $logFile" -ForegroundColor Red
    Write-Host "💡 Make sure voice bot is running and generating logs" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "🚀 To start voice bot server:" -ForegroundColor Green
    Write-Host "   uvicorn main:app --reload --port 8000" -ForegroundColor White
    Write-Host ""
    Write-Host "Then run this monitoring again" -ForegroundColor Green
    exit
}

Write-Host "✅ Log file found: $logFile" -ForegroundColor Green
Write-Host "🎯 Starting performance monitoring..." -ForegroundColor Cyan
Write-Host ""

# Simple monitoring - just show last 10 PERF entries
try {
    $content = Get-Content $logFile -Tail 10
    $perfLines = $content | Where-Object { $_ -match '\[PERF\]' }
    
    if ($perfLines.Count -gt 0) {
        Write-Host ""
        Write-Host "📊 Recent Performance Entries:" -ForegroundColor Green
        foreach ($line in $perfLines) {
            Write-Host "🔍 $line" -ForegroundColor Cyan
        }
        
        Write-Host ""
        Write-Host "Press Ctrl+C to stop monitoring..." -ForegroundColor Gray
    }
}
catch {
    Write-Host "🛑 Monitoring stopped" -ForegroundColor Red
}
finally {
    Write-Host "🚀 Monitoring ended" -ForegroundColor Green
}
