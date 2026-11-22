@echo off
echo ==============================================
echo   Starting My Expense Tracker Application
echo ==============================================
cd /d "%~dp0"
echo Opening in browser at http://localhost:5000 ...
start http://localhost:5000
python app.py
pause
