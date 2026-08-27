@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo FAIL: Run 01_SETUP_GPU_PC.cmd first.
  pause
  exit /b 1
)
"%PYTHON%" scripts\test_model_no_robot.py --device auto
echo.
pause
