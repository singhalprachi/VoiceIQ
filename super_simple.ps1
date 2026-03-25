# Super Simple Performance Monitor
Write-Host "Voice Bot Performance Monitor" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Green

if (Test-Path "logs\app.log") {
    Write-Host "Log file found" -ForegroundColor Green
    Write-Host "Performance entries:" -ForegroundColor Yellow
    Get-Content "logs\app.log" | Select-String "[PERF]" | Select-Object -First 5 | ForEach-Object {
        Write-Host $_ -ForegroundColor Cyan
    }
} else {
    Write-Host "Log file not found" -ForegroundColor Red
}

Write-Host "Press any key to continue..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
