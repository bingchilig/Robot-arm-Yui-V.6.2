@echo off
setlocal
cd /d "%~dp0"
title YUI ACT Robot Control - Safe Start

set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo FAIL: Run 01_SETUP_GPU_PC.cmd first.
  pause
  exit /b 1
)

set "ROBOT_PORT=%~1"
if "%ROBOT_PORT%"=="" set "ROBOT_PORT=AUTO"
set "CAMERA=%~2"
if "%CAMERA%"=="" set "CAMERA=0"

echo WARNING: Physical robot control will be enabled only after ENTER/R.
echo The controller connects in ESTOP and the application opens PAUSED.
echo Confirm wiring, joint calibration, camera position, clear workspace,
echo and a reachable hardware power cutoff before continuing.
echo.
choice /C YN /N /M "Continue to the PAUSED control window? [Y/N] "
if errorlevel 2 exit /b 0

"%PYTHON%" scripts\run_inference.py ^
  --device auto ^
  --policy-path "%~dp0model" ^
  --port "%ROBOT_PORT%" ^
  --camera-source "%CAMERA%" ^
  --action-scale 0.20 ^
  --max-delta 2

echo.
pause
