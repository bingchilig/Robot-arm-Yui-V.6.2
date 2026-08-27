@echo off
setlocal
title YUI ACT Train or Resume 24 Hours
set "PYTHON=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo FAIL: Run add\00_ALL_IN_ONE_24H.cmd first.
  echo.
  pause
  exit /b 1
)
"%PYTHON%" "%~dp0train_act_24h.py" --hours 24
echo.
pause
