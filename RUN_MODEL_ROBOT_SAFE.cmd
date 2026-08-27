@echo off
setlocal
cd /d "%~dp0"
title YUI ACT Robot Control - Safe Start

set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=C:\Users\USER\AppData\Local\Programs\Python\Python311\python.exe"

if not exist "%PYTHON%" (
  echo FAIL: Python 3.11 was not found.
  echo Expected: "%PYTHON%"
  echo.
  pause
  exit /b 1
)

echo The robot will open in PAUSED mode.
echo In the camera window: H=home, ENTER=start, E=stop, Q=quit.
echo.

"%PYTHON%" scripts\run_inference.py ^
  --device cpu ^
  --policy-path "models\act_pick_place\checkpoints\last\pretrained_model" ^
  --port AUTO ^
  --camera-source 1 ^
  --action-scale 0.25 ^
  --max-delta 2

echo.
pause
