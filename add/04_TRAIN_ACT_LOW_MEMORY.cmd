@echo off
setlocal
title YUI ACT Training - Low Memory
set "PYTHON=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo FAIL: Run 01_SETUP_GPU_PC.cmd first.
  echo.
  pause
  exit /b 1
)
"%PYTHON%" "%~dp0train_gpu.py" --batch-size 8 --steps 25000
echo.
pause
