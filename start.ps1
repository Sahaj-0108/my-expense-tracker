Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "  Starting My Expense Tracker Application" -ForegroundColor Green
Write-Host "==============================================" -ForegroundColor Cyan
Set-Location $PSScriptRoot
Start-Process "http://localhost:5000"
python app.py
