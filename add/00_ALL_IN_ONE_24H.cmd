@echo off
setlocal
cd /d "%~dp0.."
title YUI ACT 24-Hour All-In-One Training

echo ============================================================
echo  YUI ACT 24-HOUR ALL-IN-ONE
echo ============================================================
echo This will prepare the GPU PC, export new raw episodes,
echo calibrate RTX 4060 speed, train for about 24 GPU-hours,
echo save checkpoints, and test the final model without a robot.
echo.

set "PYTHON=%CD%\.venv\Scripts\python.exe"
if exist "%PYTHON%" (
  "%PYTHON%" -c "import torch, lerobot; raise SystemExit(0 if torch.cuda.is_available() else 1)"
  if not errorlevel 1 goto ENV_READY
)

echo [1/5] Installing or repairing the GPU environment...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%CD%\add\setup_gpu_pc.ps1"
if errorlevel 1 goto FAIL

:ENV_READY
if not exist "%PYTHON%" goto FAIL

echo.
echo [2/6] Reconciling existing LeRobot episodes to prevent duplicates...
"%PYTHON%" add\reconcile_lerobot_status.py --exclude 15
if errorlevel 1 goto FAIL

echo.
echo [3/6] Exporting every new valid raw episode to LeRobot...
"%PYTHON%" scripts\export_lerobot.py --exclude 15
if errorlevel 1 goto FAIL

echo.
echo [4/6] Checking CUDA, dataset video, and free disk space...
"%PYTHON%" add\check_gpu_pc.py
if errorlevel 1 goto FAIL

echo.
echo [5/6] Starting or resuming the calibrated 24-hour ACT run...
"%PYTHON%" add\train_act_24h.py --hours 24
if errorlevel 1 goto FAIL

echo.
echo [6/6] Testing the final model on CUDA without a robot...
"%PYTHON%" add\test_model_no_robot.py --model-root "models\act_pick_place_24h"
if errorlevel 1 goto FAIL

echo.
echo ============================================================
echo  ALL STEPS PASSED
echo  Model: models\act_pick_place_24h\checkpoints\last\pretrained_model
echo ============================================================
pause
exit /b 0

:FAIL
echo.
echo ============================================================
echo  STOPPED: Read the FAIL or traceback message above.
echo  After fixing it, run this same button again to resume.
echo ============================================================
pause
exit /b 1
