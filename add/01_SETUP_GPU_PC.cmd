@echo off
setlocal
title YUI ACT GPU Setup
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_gpu_pc.ps1"
echo.
pause
