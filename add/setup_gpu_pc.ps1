$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$AddRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $AddRoot
$VenvRoot = Join-Path $ProjectRoot ".venv"
$VenvPython = Join-Path $VenvRoot "Scripts\python.exe"
$DatasetInfo = Join-Path $ProjectRoot "data\pick_place_dataset\lerobot\meta\info.json"
$RawEpisodes = Join-Path $ProjectRoot "data\pick_place_dataset\episodes"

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

Write-Host "=== YUI ACT GPU PC SETUP ===" -ForegroundColor Cyan
Write-Host "Project: $ProjectRoot"

if (-not (Test-Path -LiteralPath $DatasetInfo) -and -not (Test-Path -LiteralPath $RawEpisodes)) {
    throw "Training data is missing. Copy the full data\pick_place_dataset folder from the original PC."
}

$nvidiaSmiCommand = Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue
$nvidiaSmiPath = if ($nvidiaSmiCommand) { $nvidiaSmiCommand.Source } else { $null }
if (-not $nvidiaSmiPath) {
    $knownNvidiaSmi = "C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"
    if (Test-Path -LiteralPath $knownNvidiaSmi) {
        $nvidiaSmiPath = $knownNvidiaSmi
    }
}
if (-not $nvidiaSmiPath) {
    Write-Host "FAIL: NVIDIA driver is not installed or nvidia-smi is unavailable." -ForegroundColor Red
    Write-Host "The official NVIDIA driver download page will open. Install the RTX 4060 driver, reboot, then run this file again."
    Start-Process "https://www.nvidia.com/Download/index.aspx"
    exit 1
}

& $nvidiaSmiPath
if ($LASTEXITCODE -ne 0) {
    throw "nvidia-smi failed. Reinstall the NVIDIA driver and reboot."
}

$Python = Find-Python311
if (-not $Python) {
    $Installer = Join-Path $env:TEMP "python-3.11.9-amd64.exe"
    $InstallerUrl = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"
    Write-Host "Downloading Python 3.11.9 from python.org..." -ForegroundColor Yellow
    Invoke-WebRequest -Uri $InstallerUrl -OutFile $Installer
    Write-Host "Installing Python 3.11.9 for the current Windows user..." -ForegroundColor Yellow
    Start-Process -FilePath $Installer -ArgumentList "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0 SimpleInstall=1" -WindowStyle Hidden -Wait
    $Python = Find-Python311
    if (-not $Python) {
        throw "Python installation finished, but Python 3.11 could not be found. Reboot Windows and run this file again."
    }
}

Write-Host "Python: $Python" -ForegroundColor Green
if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host "Creating .venv..." -ForegroundColor Yellow
    & $Python -m venv $VenvRoot
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create the Python virtual environment."
    }
}

Write-Host "Updating pip..." -ForegroundColor Yellow
& $VenvPython -m pip install --upgrade pip setuptools wheel
if ($LASTEXITCODE -ne 0) {
    throw "Failed to update pip. Check the internet connection."
}

Write-Host "Installing CUDA 12.8 PyTorch..." -ForegroundColor Yellow
& $VenvPython -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cu128
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install CUDA PyTorch. Check the internet connection and NVIDIA driver."
}

Write-Host "Installing LeRobot 0.4.4 and project packages..." -ForegroundColor Yellow
& $VenvPython -m pip install -r (Join-Path $AddRoot "requirements-gpu.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install LeRobot dependencies."
}

Write-Host "Running the Python and CUDA package check..." -ForegroundColor Yellow
& $VenvPython -c "import torch, lerobot, cv2; print('CUDA:', torch.cuda.is_available()); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NONE'); raise SystemExit(0 if torch.cuda.is_available() else 1)"
if ($LASTEXITCODE -ne 0) {
    throw "CUDA package check failed. Read the message above."
}

Write-Host "" 
Write-Host "SETUP COMPLETE" -ForegroundColor Green
Write-Host "Next: double-click add\00_ALL_IN_ONE_24H.cmd"
