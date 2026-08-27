@echo off
setlocal
title YUI ACT Model Test - No Robot
set "PYTHON=%~dp0..\.venv\Scripts\python.exe"
set "TEST_SCRIPT=%~dp0test_model_no_robot.py"
if not exist "%PYTHON%" (
  echo FAIL: Run 01_SETUP_GPU_PC.cmd first.
  echo.
  pause
  exit /b 1
)
if not exist "%TEST_SCRIPT%" (
  echo FAIL: Missing add\test_model_no_robot.py
  echo Copy the entire updated add folder, not only this CMD file.
  echo Expected: "%TEST_SCRIPT%"
  echo.
  pause
  exit /b 1
)
"%PYTHON%" "%TEST_SCRIPT%"
echo.
pause
