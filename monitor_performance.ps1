# Voice Bot Performance Monitor - PowerShell Version
Write-Host "🔍 Voice Bot Performance Monitor" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Green
Write-Host ""
Write-Host "Starting real-time performance monitoring..." -ForegroundColor Yellow
Write-Host "Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host ""
Write-Host "📊 Monitoring logs/app.log for [PERF] entries..." -ForegroundColor Cyan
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

# Start monitoring
try {
    # Get initial content
    $content = Get-Content $logFile -Tail 0
    
    # Monitor loop
    $queryCount = 0
    $totalLatency = 0
    $errorCount = 0
    
    while ($true) {
        # Get new lines
        $newContent = Get-Content $logFile -Tail 0
        $newLines = $newContent -split "`n" | Where-Object { $_ -notmatch $content }
        
        foreach ($line in $newLines) {
            if ($line -match "\[PERF\]") {
                Write-Host "🔍 $line" -ForegroundColor Cyan
                
                # Extract metrics
                if ($line -match "embedding_search:") {
                    $latency = [float]($line -split "embedding_search:" -split "ms" -split ")[0])
                    $totalLatency += $latency
                    $queryCount++
                }
                elseif ($line -match "mini_llm_generation:") {
                    $latency = [float]($line -split "mini_llm_generation:" -split "ms" -split ")[0])
                    $totalLatency += $latency
                }
                elseif ($line -match "TTS generation:") {
                    $latency = [float]($line -split "TTS generation:" -split "ms" -split ")[0])
                    $totalLatency += $latency
                }
                elseif ($line -match "ERROR") {
                    $errorCount++
                }
            }
        }
        
        $content = $newContent
        
        # Display summary every 5 queries
        if ($queryCount % 5 -eq 0) {
            $avgLatency = if ($queryCount -gt 0) { $totalLatency / $queryCount } else { 0 }
            
            Write-Host ""
            Write-Host "📊 Live Performance Metrics:" -ForegroundColor Green
            Write-Host "   Total Queries: $queryCount" -ForegroundColor White
            Write-Host "   Average Latency: $([math]::Round($avgLatency, 2))ms" -ForegroundColor White
            Write-Host "   Error Count: $errorCount" -ForegroundColor White
            
            # Performance analysis
            if ($avgLatency -lt 100) {
                Write-Host "   ✅ Excellent performance!" -ForegroundColor Green
            }
            elseif ($avgLatency -lt 200) {
                Write-Host "   ✅ Good performance" -ForegroundColor Yellow
            }
            elseif ($avgLatency -lt 500) {
                Write-Host "   ⚠️ Moderate performance" -ForegroundColor Yellow
            }
            else {
                Write-Host "   ❌ Poor performance" -ForegroundColor Red
            }
            
            Write-Host ""
            Write-Host "Press Ctrl+C to stop monitoring..." -ForegroundColor Gray
        }
        
        Start-Sleep -Seconds 1
    }
}
catch {
    Write-Host "🛑 Monitoring stopped" -ForegroundColor Red
    Write-Host "Final Stats: Queries=$queryCount, Errors=$errorCount" -ForegroundColor Yellow
}
finally {
    Write-Host "🚀 Monitoring ended" -ForegroundColor Green
}
