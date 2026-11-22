@echo off
echo ====================================================
echo   Pushing My Expense Tracker to GitHub (Sahaj-0108)
echo ====================================================
cd /d "%~dp0"

echo.
echo Make sure you have created the empty repository:
echo   https://github.com/new  with name "my-expense-tracker"
echo.
pause

git push -u origin main

echo.
echo ====================================================
echo   Done! Check https://github.com/Sahaj-0108/my-expense-tracker
echo ====================================================
pause
