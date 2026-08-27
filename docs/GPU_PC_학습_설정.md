# RTX 4060 GPU PC 학습 설정

이 문서는 USB로 프로젝트를 옮긴 Windows GPU PC에서 ACT 학습을 시작하는 순서입니다.

## 1. 복사해야 하는 파일

프로젝트 코드와 아래 학습 데이터가 함께 있어야 합니다.

```text
data/pick_place_dataset/lerobot/
  meta/info.json
  meta/stats.json
  data/...
  videos/...
```

정상 변환본은 36 episodes, 24,866 frames, 약 440 MiB입니다.
`episodes/` 원본은 학습에 필수는 아니지만 반드시 별도로 보관하는 것을 권장합니다.

새 PC에서는 한글과 공백이 없는 짧은 경로를 권장합니다.

```text
C:\robot\yui_v6
```

기존 PC의 `.venv` 또는 Python 설치 폴더는 복사하지 않습니다.

## 2. NVIDIA 드라이버 확인

PowerShell에서 실행합니다.

```powershell
nvidia-smi
```

표 안에 `NVIDIA GeForce RTX 4060`이 보여야 합니다.
명령을 찾을 수 없거나 GPU가 나오지 않으면 NVIDIA 드라이버를 설치하고 재부팅합니다.

## 3. Python 3.11 가상환경

Python 3.11 64-bit를 설치한 다음 프로젝트 폴더에서 실행합니다.

```powershell
cd "C:\robot\yui_v6"
py -3.11 -m venv .venv
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
```

PowerShell을 새로 열 때마다 프로젝트 폴더에서 아래 활성화 명령을 다시 실행합니다.

```powershell
.\.venv\Scripts\Activate.ps1
```

## 4. CUDA PyTorch와 LeRobot 설치

RTX 4060용 CUDA 12.8 PyTorch를 먼저 설치합니다.

```powershell
python -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r requirements.txt
```

PyTorch pip 패키지에는 필요한 CUDA 런타임이 포함되므로 일반적인 학습에는 별도 CUDA Toolkit 설치가 필요하지 않습니다.

## 5. 전체 검사

```powershell
python scripts/check_training_setup.py
```

정상 마지막 줄:

```text
READY: GPU, packages, video decoding, and dataset are available for ACT training.
```

현재 데이터의 정상 값:

```text
GPU:      NVIDIA GeForce RTX 4060
Episodes: 36
Frames:   24866
FPS:      20
Image:    (3, 480, 640)
State:    (6,)
Action:   (6,)
```

## 6. ACT 학습

명령 확인만 먼저 실행합니다.

```powershell
python scripts/train_act.py --device cuda --dry-run
```

실제 학습:

```powershell
python scripts/train_act.py --device cuda
```

기본 설정은 `batch_size=10`, `steps=25000`이며 현재 데이터 기준 약 10 epochs입니다.
RTX 4060에서 메모리 부족이 발생하면 아래처럼 낮춥니다.

```powershell
python scripts/train_act.py --device cuda --batch-size 8 --steps 25000
```

학습 결과는 아래에 저장됩니다.

```text
models/act_pick_place/checkpoints/
```

학습 중에는 절전 모드를 끄고 노트북이라면 전원 어댑터를 연결합니다.
