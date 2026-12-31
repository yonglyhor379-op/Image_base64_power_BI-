@echo off
rem Update the data once and refresh the open Power BI report
powershell -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0src\update_dashboard.ps1"
pause
