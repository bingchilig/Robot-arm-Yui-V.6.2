@echo off
setlocal
title YUI ACT Training - RTX 4060
set "PYTHON=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo FAIL: Run 01_SETUP_GPU_PC.cmd first.
  echo.
  pause
  exit /b 1
)
"%PYTHON%" "%~dp0train_gpu.py"
echo.
pause
