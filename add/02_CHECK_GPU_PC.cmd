@echo off
setlocal
title YUI ACT GPU Check
set "PYTHON=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo FAIL: Run 01_SETUP_GPU_PC.cmd first.
  echo.
  pause
  exit /b 1
)
"%PYTHON%" "%~dp0check_gpu_pc.py"
echo.
pause
