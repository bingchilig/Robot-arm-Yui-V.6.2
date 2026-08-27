# YUI ACT 프로젝트 전체 인수인계

작성 시각: 2026-08-24, Asia/Seoul

이 문서는 학습용 RTX 4060 PC의 Codex가 이전 대화 없이 작업을 이어가기 위한 단일 인수인계 문서다. 학습 PC의 Codex는 먼저 이 문서와 실제 파일 시스템을 읽고, 아래의 `현재 즉시 해야 할 작업`부터 진행한다.

## 학습 PC Codex에게 주는 작업 지시

1. 학습 PC 프로젝트 루트는 `C:\YUI V.6.1\유이 v.6.1`이다.
2. 현재 목표는 누락된 raw 이미지를 복구하고, 50개 유효 에피소드를 LeRobot 형식으로 변환한 다음 RTX 4060에서 약 24시간 ACT 학습을 시작하거나 재개하는 것이다.
3. 사용자는 초보자다. CMD 명령과 PowerShell 명령을 명확히 구분하고, 공백과 한글이 포함된 모든 경로를 큰따옴표로 감싸라.
4. 파일 상태를 실제로 검사한 뒤 판단하라. 탐색기에서 이미지 몇 장이 열리는 것만으로 전체 데이터가 정상이라고 판단하지 마라.
5. `local/pick_place_dataset`은 로컬 LeRobot 식별자다. Hugging Face 로그인이나 업로드를 요구하지 마라.
6. 원본 `data\pick_place_dataset\episodes`와 `metadata`를 삭제하지 마라. 불완전한 LeRobot 폴더는 보관 이름으로 옮긴 뒤 재생성한다.
7. 물리 로봇은 배선 접촉 시 갑자기 튀는 문제가 해결되지 않았다. 학습과 no-robot 검사는 진행해도 되지만 실제 모델 제어는 배선과 전원을 고치기 전까지 실행하지 마라.
8. 장시간 학습이 중단되면 기존 체크포인트를 삭제하지 말고 같은 버튼으로 재개한다.
9. 최종 모델이 생겨도 바로 로봇을 움직이지 말고, 먼저 `add\07_TEST_24H_MODEL.cmd`의 no-robot CUDA 검사를 통과시킨다.

## 현재 컴퓨터와 경로

### 원본/수집 PC

```text
C:\Users\USER\Desktop\유이 v.6
```

이 경로의 raw 데이터 1~51번은 현재 실제 파일 검사 기준으로 정상이다. 이 컴퓨터에 전송용 ZIP도 생성되어 있다.

### 학습용 RTX 4060 PC

```text
C:\YUI V.6.1\유이 v.6.1
```

주요 경로:

```text
프로젝트 루트:       C:\YUI V.6.1\유이 v.6.1
가상환경 Python:     C:\YUI V.6.1\유이 v.6.1\.venv\Scripts\python.exe
raw 에피소드:        C:\YUI V.6.1\유이 v.6.1\data\pick_place_dataset\episodes
raw 메타데이터:      C:\YUI V.6.1\유이 v.6.1\data\pick_place_dataset\metadata
LeRobot 데이터셋:    C:\YUI V.6.1\유이 v.6.1\data\pick_place_dataset\lerobot
24시간 모델 출력:    C:\YUI V.6.1\유이 v.6.1\models\act_pick_place_24h
24시간 학습 로그:    C:\YUI V.6.1\유이 v.6.1\logs\training_24h
```

사용자가 보여 준 `C:\YUI V.6.1\유이 v.6.1>` 프롬프트는 PowerShell이 아니라 CMD다. `Test-Path`는 PowerShell 전용이므로 CMD에서 직접 실행하면 안 된다.

## 지금까지 만든 시스템

- Arduino 기반 6축 마스터암과 6축 팔로워암의 teleoperation 시스템이다.
- 마스터암의 가변저항 6개를 읽어 팔로워암의 MG90S 계열 서보 6개를 제어한다.
- 데이터 수집 중에는 Arduino가 검증된 마스터-팔로워 추종을 직접 수행한다.
- Python은 Arduino의 `TEL` 텔레메트리를 읽고 카메라 이미지, 상태, 행동을 20Hz로 기록한다.
- 학습은 LeRobot 0.4.4의 ACT imitation-learning policy를 사용한다.
- 현재 카메라 입력은 한 개이며 feature 이름은 `observation.images.front`다.
- 현재 실제 카메라는 Iriun Webcam의 OpenCV index `1`이다.
- 카메라 확인 결과는 `640x480`, 3채널이었다. 표시 FPS가 `-1`이어도 실제 프레임이 읽히면 사용할 수 있다.
- Arduino는 수집 PC에서 `COM13`이었지만, 다른 PC나 재연결 후 바뀔 수 있으므로 실행에는 `--port AUTO`를 우선 사용한다.

## Arduino와 로봇 핵심값

업로드해야 하는 펌웨어:

```text
arduino\follower_controller\follower_controller.ino
```

설정:

```text
보드 통신 속도: 115200 baud
가변저항 핀: A0, A1, A2, A3, A4, A5
서보 핀 J1~J6: 10, 5, 6, 9, 3, 11
potMin: 0, 2, 0, 0, 0, 0
potMax: 1002, 990, 1017, 1022, 1022, 1022
servoMin: 0, 0, 0, 0, 0, 0
servoMax: 180, 180, 180, 180, 180, 180
FILTER_ALPHA: 0.10
SERVO_DEADBAND: 3
ENDPOINT_SNAP: 10
서보 갱신 간격: 20ms
텔레메트리 간격: 50ms
```

홈 자세는 사용자가 실제 로봇을 맞춘 값이며 임의로 바꾸지 않는다.

```text
J1=85, J2=98, J3=180, J4=180, J5=92, J6=0
```

J6 그리퍼는 일반 접촉각을 20도로 두고, 마스터암이 끝점까지 갔을 때만 0도를 명령해 추가 파지력을 주도록 펌웨어에 반영되어 있다.

Arduino가 연결됐지만 Python에서 `TEL`을 못 받는다면 다음을 확인한다.

1. 위의 `follower_controller.ino`가 실제 Arduino에 업로드됐는가.
2. Arduino Serial Monitor와 Serial Plotter가 닫혀 있는가.
3. baudrate가 115200인가.
4. 다른 프로그램이 COM 포트를 점유하지 않는가.

## 물리 안전 문제

미해결 상태:

- 선을 건드리면 팔로워암이 의도하지 않게 갑자기 튀며 파손될 것처럼 움직이는 현상이 있다.
- 이 현상은 모델 문제가 아니라 전원, 공통 GND, 가변저항 신호선, 커넥터 접촉, 서보 전류 부족 또는 노이즈 가능성이 높다.
- 이 문제를 해결하기 전에는 학습된 모델로 실제 로봇을 제어하지 않는다.
- 소프트 E-stop은 서보 토크를 유지한 채 현재 명령 자세를 유지한다. 사람이나 장비가 위험하면 키보드가 아니라 서보 전원을 물리적으로 차단해야 한다.

실제 추론을 허용하기 전 최소 확인 사항:

1. 서보 전원과 Arduino 전원의 접지 기준이 안정적으로 공통 연결돼 있는가.
2. 서보 전원을 Arduino 5V 핀에서 직접 공급하지 않는가.
3. 가변저항 신호선과 GND가 흔들리지 않는가.
4. 각 관절을 낮은 속도와 작은 범위로 움직여도 튀지 않는가.
5. 실제 제어 시작 시 `--action-scale 0.25 --max-delta 2`를 유지하는가.

## 데이터 수집 조작 방식

카메라 창 `Imitation Dataset Recorder`를 클릭한 뒤 키를 입력한다.

| 키 | 동작 |
|---|---|
| `ENTER` | READY에서는 새 기록 시작, RECORDING에서는 검증 후 저장 |
| `SPACE` | ENTER와 같은 시작/저장 토글 |
| `D` | 현재 기록 중 에피소드만 완전 폐기, 추종 계속 |
| `BACKSPACE` | 현재 기록 폐기, 홈 이동, 즉시 마스터암 추종, 기록은 시작하지 않음 |
| `H` | BACKSPACE와 동일한 홈 이동 및 추종 복귀 |
| `5` 또는 `E` | 현재 기록 완전 폐기 후 현재 자세에서 소프트 비상정지 |
| `R` | 기록 없이 마스터암 추종 재개 |
| `Q` 또는 `ESC` | 종료, 미저장 에피소드는 폐기 |

데이터 수집 명령의 현재 권장 형태:

```bat
.venv\Scripts\python.exe scripts\record_dataset.py --port AUTO --camera-source 1 --control-mode arduino_teleop --disable-lerobot
```

raw 저장이 검증된 후 LeRobot 동시 저장을 원하면 `--disable-lerobot`만 제거할 수 있다. 다만 현재처럼 대량 데이터를 다른 PC로 옮길 때는 raw를 먼저 안전하게 보존하고 나중에 일괄 변환하는 방식이 더 명확하다.

## 원본 PC 데이터의 현재 정확한 상태

2026-08-24 실제 파일 검사 결과:

```text
raw 디렉터리: episode_000001 ~ episode_000051 모두 존재
raw 전체 에피소드: 51개
raw 전체 프레임: 38,382
raw 전체 길이: 1,916.98초
제외 에피소드: 15번
15번 프레임: 46
15번 길이: 2.25초
유효 에피소드: 50개
유효 프레임: 38,336
유효 길이: 1,914.73초
기록 FPS: 20
```

15번은 5초 미만의 짧은 데이터이므로 모든 변환과 학습에서 `--exclude 15`를 사용한다.

과거에 8번과 9번 삭제 요청이 있었지만, 현재 실제 데이터 폴더에는 1~51번이 모두 존재한다. 현재 자동화의 명시적 제외 대상은 15번 하나다. 8번과 9번을 임의로 다시 삭제하지 말고, 현재 파일 시스템과 사용자의 최신 지시를 우선한다.

### 기존 LeRobot 변환 상태

원본 PC의 현재 LeRobot 데이터셋:

```text
LeRobot 에피소드: 36개
LeRobot 프레임: 24,866
FPS: 20
영상: 640x480 AV1 MP4
대응 raw: 1~37번 중 15번 제외
meta episode parquet: 36개
data parquet: 36개
video: 36개
```

raw 메타데이터 상태:

```text
1~37번 중 15번 제외: READY_RECOVERED
15번과 38~51번: DISABLED
```

새 데이터 38~51번은 14개 에피소드, JPG 13,470장이다. 이를 기존 36개와 합치면 유효 데이터 50개, 38,336프레임이 된다.

## 전송용 ZIP

원본 PC에 다음 파일을 생성하고 ZIP 내부까지 검증했다.

```text
C:\Users\USER\Desktop\유이 v.6\GPU_TRANSFER_EPISODES_38_51.zip
```

검증값:

```text
파일 크기: 1,352,150,292 bytes
포함 에피소드: 38~51번
포함 JPG: 13,470장
episode_000051 마지막 frame_001284.jpg 포함: True
SHA256: 65BA5BC6D96C29FF600D19F224F5F2549D5874BE4EB28ECE2B2E4F547ACD43D4
```

ZIP은 학습 PC의 다음 폴더에 풀어야 한다.

```text
C:\YUI V.6.1\유이 v.6.1\data\pick_place_dataset\episodes
```

압축을 풀 때 `episode_000038`부터 `episode_000051`이 위 `episodes` 폴더 바로 아래에 위치해야 한다. `episodes\episodes` 또는 `episode_000051\episode_000051`처럼 한 단계 중첩되면 안 된다. 기존 파일 교체 질문에는 `모두 바꾸기`를 선택한다.

## 학습 PC에서 현재 확인된 문제

### 문제 1: 불완전한 LeRobot 폴더와 가짜 401

학습 PC의 `lerobot\meta\info.json`은 있었지만 `lerobot\meta\episodes`에 parquet가 없었다. LeRobot이 로컬 로드에 실패한 뒤 `local/pick_place_dataset`을 Hugging Face에서 찾으려 하면서 다음 401이 표시됐다.

```text
RepositoryNotFoundError: 401 Client Error
https://huggingface.co/api/datasets/local/pick_place_dataset/refs
```

이것은 인증 문제가 아니다. 로컬 LeRobot 데이터셋 복사가 불완전했던 것이 원인이다. Hugging Face 로그인을 하지 않는다.

복구 파일은 `add\reconcile_lerobot_status.py`다. 수정본 특징:

```text
줄 수: 현재 보완 후 약 199줄
문자열: INCOMPLETE LEROBOT DATASET
문자열: ARCHIVED:
문자열: RESET PASS
문자열: INCONSISTENT STATUS
```

수정본은 다음 상태를 자동 처리한다.

1. `info.json` 또는 episode parquet가 없으면 불완전한 `lerobot` 폴더를 `lerobot_incomplete_날짜`로 보관한다.
2. raw 메타데이터의 LeRobot 상태를 `DISABLED`로 초기화한다.
3. LeRobot 폴더를 사용자가 이미 지웠는데 raw 상태만 READY인 경우도 상태를 초기화한다.
4. 다음 단계에서 유효 raw 에피소드를 깨끗한 LeRobot 데이터셋으로 다시 만든다.

과거 학습 PC 오류에는 다음 줄이 있었다.

```text
reconcile_lerobot_status.py line 44
reconcile_lerobot_status.py line 123
```

이것은 수정 전 구버전 파일이었다. 학습 PC Codex는 실제 파일에서 위 복구 문자열이 존재하는지 확인해야 한다. 없다면 원본 PC의 최신 `add` 폴더로 덮어쓴다. `add\add` 중첩 복사가 되지 않게 주의한다.

CMD 확인 명령:

```bat
cd /d "C:\YUI V.6.1\유이 v.6.1"
findstr /c:"INCOMPLETE LEROBOT DATASET" "add\reconcile_lerobot_status.py"
findstr /c:"INCONSISTENT STATUS" "add\reconcile_lerobot_status.py"
```

### 문제 2: 학습 PC raw 이미지 누락

LeRobot export 검증에서 38~51번 14개가 모두 실패했고 다음과 같은 메시지가 출력됐다.

```text
Missing image: images\front\frame_000894.jpg
...
Missing image: images\front\frame_001284.jpg
Stopped because 14 episode(s) failed validation.
```

학습 PC에서 51번을 직접 확인한 실제 결과:

```text
frame_001284.jpg 존재: False
episode_000051\images\front JPG 수: 0
episode_000051\steps.jsonl 줄 수: 1285
```

즉 메타데이터는 1,285프레임이지만 프로그램이 요구하는 정확한 `images\front` 폴더에는 JPG가 한 장도 없었다. 사용자가 탐색기에서 열어 본 이미지는 다른 위치의 파일이었을 가능성이 높다. 위 전송용 ZIP을 정확한 위치에 풀어야 한다.

복구 후 학습 PC CMD에서 다음만 실행해 확인한다.

```bat
cd /d "C:\YUI V.6.1\유이 v.6.1"
if exist ".\data\pick_place_dataset\episodes\episode_000051\images\front\frame_001284.jpg" (echo True) else (echo False)
dir /b /a-d ".\data\pick_place_dataset\episodes\episode_000051\images\front\*.jpg" | find /c /v ""
find /c /v "" < ".\data\pick_place_dataset\episodes\episode_000051\steps.jsonl"
```

정상 결과:

```text
True
1285
1285
```

## 현재 즉시 해야 할 작업

학습 PC Codex는 다음 순서를 지킨다.

1. 프로젝트 루트가 `C:\YUI V.6.1\유이 v.6.1`인지 확인한다.
2. `GPU_TRANSFER_EPISODES_38_51.zip`이 학습 PC로 복사됐는지 확인한다.
3. ZIP의 SHA256과 위 값을 비교한다. 다르면 다시 복사한다.
4. ZIP을 `data\pick_place_dataset\episodes`에 풀고 51번의 JPG 수가 1,285인지 확인한다.
5. 가능하면 38~51번 각각에서 `steps.jsonl`이 요구하는 이미지가 모두 존재하는지 검사한다.
6. `add\reconcile_lerobot_status.py`에 `INCOMPLETE LEROBOT DATASET`과 `INCONSISTENT STATUS`가 있는지 확인한다.
7. 최신 `add`, `scripts`, `src`가 학습 PC에 있는지 확인한다.
8. 물리 로봇을 연결하거나 제어하지 않은 채 `add\00_ALL_IN_ONE_24H.cmd`를 실행한다.
9. export가 끝나면 LeRobot이 50 episodes, 38,336 frames, 20 FPS인지 확인한다.
10. CUDA 검사 후 24시간 학습을 시작하거나 기존 체크포인트에서 재개한다.
11. 학습 완료 후 no-robot CUDA 모델 테스트 결과를 확인한다.

ZIP SHA256을 CMD에서 확인하는 명령:

```bat
powershell.exe -NoProfile -Command "(Get-FileHash -LiteralPath 'C:\YUI V.6.1\유이 v.6.1\GPU_TRANSFER_EPISODES_38_51.zip' -Algorithm SHA256).Hash"
```

## 24시간 자동화 버튼

프로젝트 루트에서 실행:

```bat
add\00_ALL_IN_ONE_24H.cmd
```

이 버튼이 수행하는 단계:

1. Python 3.11과 `.venv` 및 CUDA 패키지 준비
2. 기존 LeRobot과 raw READY 상태 정합성 복구
3. 15번을 제외한 유효 raw 에피소드 LeRobot 변환
4. CUDA, 데이터 영상 디코딩, 여유 디스크 검사
5. RTX 4060 속도 보정 후 약 24 GPU-hour ACT 학습 또는 재개
6. 최종 모델을 실제 로봇 없이 CUDA로 테스트

불완전한 LeRobot 폴더를 복구할 때 예상되는 출력:

```text
INCOMPLETE LEROBOT DATASET: ...
ARCHIVED: ...\lerobot_incomplete_...
RESET PASS: raw episodes will be exported into a clean LeRobot dataset.
```

그 뒤 깨끗한 상태에서는 15번을 제외한 50개를 처음부터 export할 수 있다. 기존 36개 LeRobot 데이터가 완전히 정상이고 raw 매핑이 일치한다면 기존 36개를 보존하고 새 14개만 export할 수도 있다. 최종 결과가 50 episodes, 38,336 frames인지가 중요하다.

## GPU 환경 설정

`add\setup_gpu_pc.ps1`과 `add\requirements-gpu.txt`의 현재 목표 버전:

```text
Python: 3.11.9
PyTorch: 2.10.0 CUDA 12.8 wheel
torchvision: 0.25.0 CUDA 12.8 wheel
LeRobot: 0.4.4
OpenCV: >=4.9,<4.13
pyserial: >=3.5,<4.0
numpy: >=1.24
```

자동 설정은 NVIDIA driver와 `nvidia-smi`를 먼저 검사한다. Python 3.11이 없으면 설치하고 `.venv`를 만든다. 학습 전 프로젝트 드라이브에 최소 25GiB 여유 공간을 요구한다.

`torchcodec is not available, falling back to pyav` 류의 메시지는 현재 구성에서는 치명적 오류가 아니다. 코드가 LeRobot 데이터 로드 시 `video_backend="pyav"`를 명시한다. 실제 프레임 디코딩이 성공하는지는 `add\check_gpu_pc.py`가 확인한다.

## 24시간 학습 설정

파일:

```text
add\train_act_24h.py
```

동작:

```text
출력 폴더: models\act_pick_place_24h
초기 속도 보정: 2,000 steps
batch 후보: 12 -> CUDA OOM 시 10 -> OOM 시 8
AMP: true
num_workers: 4
W&B: disabled
Hub 업로드: disabled
체크포인트: 속도 기준 약 2시간 간격
목표 시간: 24 active GPU-hours
최대 목표 step 보호값: 1,000,000
최소 여유 공간: 25GiB
```

2,000 step 보정에 걸린 실제 시간으로 RTX 4060의 steps/sec를 계산하고, 약 24시간이 되도록 target steps를 자동 결정한다. 따라서 고정 epoch 수가 아니라 실제 GPU 속도에 맞춰 step 수가 달라진다. batch 12가 가능하면 사용하고, OOM이면 실패 출력을 보존한 뒤 더 작은 batch로 재시도한다.

학습 계획 파일:

```text
models\act_pick_place_24h\training_24h_plan.json
```

학습 로그:

```text
logs\training_24h\날짜_단계.log
```

체크포인트:

```text
models\act_pick_place_24h\checkpoints\숫자\pretrained_model
models\act_pick_place_24h\checkpoints\last\pretrained_model
```

학습 도중 종료되면 같은 `add\00_ALL_IN_ONE_24H.cmd` 또는 `add\06_TRAIN_OR_RESUME_24H.cmd`를 다시 실행한다. 계획 파일의 데이터 에피소드 수와 프레임 수가 현재 데이터와 일치해야 재개한다. 학습 시작 후 데이터셋을 바꾸지 않는다.

## 기존 모델과 새 모델 구분

원본 PC에는 과거 20,000 step 모델이 있다.

```text
models\act_pick_place\checkpoints\020000\pretrained_model
```

이 모델은 존재하지만 새로 모은 50개 전체 데이터를 대상으로 하는 24시간 모델이 아니다. 지우지 말고 비교용으로 보존한다.

새 24시간 모델은 별도 경로를 사용한다.

```text
models\act_pick_place_24h\checkpoints\last\pretrained_model
```

현재 원본 PC 검사 기준으로 `models\act_pick_place_24h`는 아직 존재하지 않았다. 즉 24시간 학습은 아직 완료되지 않았다.

## 학습 완료 후 no-robot 검사

학습 PC에서 실행:

```bat
add\07_TEST_24H_MODEL.cmd
```

또는 전체 자동화의 6단계가 자동 실행한다. 성공 기준:

```text
PASS: The checkpoint, processors, dataset video, and CUDA inference all work without a robot.
```

이 검사는 LeRobot 데이터에서 여러 프레임을 읽고, 전처리기, ACT policy, 후처리기를 CUDA에서 실행한 뒤 6개 관절 예측이 유한한 숫자인지 확인한다. 이것은 실제 pick-and-place 성공률 검사가 아니며, 모델 파일과 추론 파이프라인이 기술적으로 동작한다는 검사다.

## 실제 로봇 모델 테스트

모델 파일을 원본/로봇 PC로 옮긴 후 사용할 안전 시작 버튼:

```text
RUN_MODEL_ROBOT_SAFE_24H.cmd
```

현재 버튼 설정:

```text
policy: models\act_pick_place_24h\checkpoints\last\pretrained_model
port: AUTO
camera-source: 1
action-scale: 0.25
max-delta: 2 degrees per control step
시작 상태: PAUSED
ENTER 또는 R: 모델 제어 시작
E: 소프트 비상정지
H: 홈
Q 또는 ESC: 종료
```

주의: 현재 버튼은 `--device cpu`다. 학습 PC가 아니라 로봇이 연결된 원본 PC에서 모델을 시험하기 위한 보수적 설정이다. 물리 배선 튐 문제를 해결하고, no-robot 테스트를 통과하고, 로봇 주변을 비운 뒤에만 사용한다.

## 이미 해결된 주요 소프트웨어 문제

1. Unicode 한글 경로에서 OpenCV `cv2.imwrite`가 실패하던 문제를 `cv2.imencode`와 `Path.write_bytes` 방식으로 수정했다.
2. `CAMERA_SOURCE is empty` 문제는 카메라 index `1`을 인자로 전달하도록 정리했다.
3. RTSP/FFmpeg 30초 timeout 대신 Iriun 가상 웹캠 index `1`을 사용한다.
4. Arduino가 연결돼도 `TEL`이 없던 문제는 올바른 follower controller 펌웨어와 115200 baud를 요구하도록 오류 메시지를 개선했다.
5. Windows 모델 경로를 Hugging Face repo id로 오인하던 문제는 로컬 절대 경로로 해석하고 `local_files_only=True`를 사용하도록 수정했다.
6. 모델 경로의 `checkpoints\last`가 없으면 최신 숫자 체크포인트를 찾도록 했다.
7. SPACE와 ENTER를 에피소드 시작/저장 토글로 만들었다.
8. BACKSPACE/H 홈 후 즉시 teleop 추종으로 돌아가되 기록은 시작하지 않도록 했다.
9. `5`/`E` 비상정지 시 현재 미저장 에피소드를 완전히 폐기하도록 했다.
10. 불완전한 LeRobot 데이터와 raw READY 상태 불일치를 자동 복구하도록 했다.

## LeRobot이 담당하는 것

- raw `steps.jsonl`, JPG, 관절 상태와 행동을 표준 데이터셋 구조로 변환한다.
- 카메라 프레임을 MP4 video feature로 저장하고, 관절값과 인덱스를 parquet로 저장한다.
- ACT policy 학습, 체크포인트, 전처리/후처리 설정을 관리한다.
- 모델 로드와 `select_action` 추론 인터페이스를 제공한다.

`lerobot` 폴더에는 raw JPG가 그대로 보이지 않을 수 있다. 현재 설정은 영상 feature를 사용하므로 카메라 데이터는 주로 `lerobot\videos\...\*.mp4`에 들어간다. 하지만 `lerobot\meta\episodes\...\*.parquet`와 `lerobot\data\...\*.parquet`도 반드시 있어야 정상 데이터셋이다.

## 아직 구현하거나 검증하지 않은 항목

- 24시간 전체 학습은 아직 실제 RTX 4060에서 완료되지 않았다.
- 새 50개 데이터 모델의 실제 로봇 성공률 평가는 아직 하지 않았다.
- 강화학습 보강은 구현되지 않았다. 현재는 ACT imitation learning만 사용한다.
- 두 번째 카메라는 추가하지 않았다. 현재 모델과 데이터 스키마는 top/front view 한 대만 사용한다.
- 물리 배선 접촉 시 로봇이 튀는 문제는 해결되지 않았다.
- 그리퍼 J6의 20도 접촉 후 0도 preload 변경은 코드에 있지만 실제 파지 개선 정도는 반복 검증이 필요하다.

## 최종 완료 조건

학습 PC Codex는 다음이 모두 확인돼야 작업을 완료로 보고한다.

1. raw 50개 유효 에피소드가 검증을 통과한다.
2. LeRobot 데이터셋이 정확히 50 episodes, 38,336 frames, 20 FPS다.
3. CUDA가 RTX 4060을 인식한다.
4. `training_24h_plan.json`이 생성된다.
5. 약 24 GPU-hour 목표 checkpoint까지 학습이 끝난다.
6. `checkpoints\last\pretrained_model` 또는 가장 큰 숫자 checkpoint가 정상이다.
7. no-robot CUDA 테스트가 PASS한다.
8. 최종 모델 경로, 실제 step, batch size, effective epochs, 학습 시간, 테스트 결과를 사용자에게 한국어로 알려준다.

## Codex가 사용자에게 보고할 형식

긴 내부 로그를 그대로 던지지 말고 다음 핵심을 한국어로 설명한다.

```text
현재 단계:
데이터 episodes/frames:
GPU와 CUDA 상태:
선택된 batch size:
목표/현재 step:
예상 또는 실제 남은 시간:
최근 checkpoint:
no-robot 테스트 결과:
사용자가 다음에 할 정확한 한 가지 행동:
```

오류가 발생하면 오류의 마지막 줄만 보지 말고, 가장 처음 발생한 예외와 그 직전 실행 단계 `[n/6]`를 함께 확인한다.
