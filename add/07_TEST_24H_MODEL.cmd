@echo off
setlocal
title YUI ACT Test 24-Hour Model - No Robot
set "PYTHON=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo FAIL: Run add\00_ALL_IN_ONE_24H.cmd first.
  echo.
  pause
  exit /b 1
)
"%PYTHON%" "%~dp0test_model_no_robot.py" --model-root "models\act_pick_place_24h"
echo.
pause
