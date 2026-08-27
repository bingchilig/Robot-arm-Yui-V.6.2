$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$DeployRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvRoot = Join-Path $DeployRoot ".venv"
$VenvPython = Join-Path $VenvRoot "Scripts\python.exe"
$ModelConfig = Join-Path $DeployRoot "model\config.json"

function Find-Python311 {
    $defaultPython = Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\python.exe"
    if (Test-Path -LiteralPath $defaultPython) {
        return $defaultPython
    }
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        $resolved = & $launcher.Source -3.11 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $resolved -and (Test-Path -LiteralPath $resolved.Trim())) {
            return $resolved.Trim()
        }
    }
    return $null
}

Write-Host "=== YUI ACT DEPLOYMENT SETUP ===" -ForegroundColor Cyan
Write-Host "Folder: $DeployRoot"

if (-not (Test-Path -LiteralPath $ModelConfig)) {
    throw "Model is missing: $ModelConfig"
}

$TorchDevice = "cpu"
$TorchIndex = "https://download.pytorch.org/whl/cpu"
$NvidiaSmi = Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue
if ($NvidiaSmi) {
    & $NvidiaSmi.Source
    if ($LASTEXITCODE -eq 0) {
        $TorchDevice = "cuda"
        $TorchIndex = "https://download.pytorch.org/whl/cu128"
    }
}
if ($TorchDevice -eq "cpu") {
    $DisplayDevices = (& pnputil.exe /enum-devices /class Display 2>$null | Out-String)
    if ($DisplayDevices -match "Intel\(R\).*Arc|Intel.*Arc.*Graphics") {
        $TorchDevice = "xpu"
        $TorchIndex = "https://download.pytorch.org/whl/xpu"
    }
}
Write-Host "Selected inference device: $TorchDevice" -ForegroundColor Green

$Python = Find-Python311
if (-not $Python) {
    throw "Python 3.11 x64 is required. Install it from python.org, then run this file again."
}
if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host "Creating .venv..." -ForegroundColor Yellow
    & $Python -m venv $VenvRoot
    if ($LASTEXITCODE -ne 0) { throw "Failed to create .venv." }
}

Write-Host "Updating pip..." -ForegroundColor Yellow
& $VenvPython -m pip install --upgrade pip setuptools wheel
if ($LASTEXITCODE -ne 0) { throw "Failed to update pip." }

Write-Host "Installing PyTorch for $TorchDevice..." -ForegroundColor Yellow
& $VenvPython -m pip install torch==2.10.0 torchvision==0.25.0 --index-url $TorchIndex
if ($LASTEXITCODE -ne 0) { throw "Failed to install PyTorch for $TorchDevice." }

Write-Host "Installing LeRobot and deployment packages..." -ForegroundColor Yellow
& $VenvPython -m pip install -r (Join-Path $DeployRoot "requirements-deploy.txt")
if ($LASTEXITCODE -ne 0) { throw "Failed to install deployment packages." }

Write-Host "Running model-only $TorchDevice test (no camera, Arduino, or robot)..." -ForegroundColor Yellow
& $VenvPython (Join-Path $DeployRoot "scripts\test_model_no_robot.py") --device $TorchDevice
if ($LASTEXITCODE -ne 0) { throw "The model-only test failed." }

Write-Host "SETUP AND MODEL TEST COMPLETE" -ForegroundColor Green
Write-Host "Read README_DEPLOY_KO.md before connecting servo power."
