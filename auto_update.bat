@echo off
rem Keep running: update and refresh whenever new images or product data appear
powershell -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0src\update_dashboard.ps1" -Watch
pause
