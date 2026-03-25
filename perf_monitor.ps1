# Simple Performance Monitor - PowerShell Command
Write-Host "🔍 Voice Bot Performance Monitor" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Green
Write-Host ""
Write-Host "Showing last 10 performance entries..." -ForegroundColor Yellow
Write-Host ""

# Simple log monitoring
if (Test-Path "logs\app.log") {
    Get-Content "logs\app.log" -Tail 10 | Select-String "[PERF]" | ForEach-Object {
        Write-Host "🔍 $_" -ForegroundColor Cyan
    }
} else {
    Write-Host "❌ Log file not found: logs\app.log" -ForegroundColor Red
    Write-Host "💡 Make sure voice bot is running" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "🚀 To start voice bot: uvicorn main:app --reload --port 8000" -ForegroundColor Green
}

Write-Host ""
Write-Host "Press any key to continue..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
