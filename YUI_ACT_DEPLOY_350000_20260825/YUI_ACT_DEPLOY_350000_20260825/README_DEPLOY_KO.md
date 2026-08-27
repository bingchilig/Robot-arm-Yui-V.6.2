# YUI ACT 350,000-step 배포본

이 패키지는 학습 데이터 없이 최종 ACT 모델을 다른 Windows PC에서 실행하기 위한 파일입니다.
Arduino가 모델을 직접 실행하는 구조가 아닙니다. PC가 카메라 영상과 Arduino의 6축 상태를 받아 ACT 추론을 수행하고, 안전 필터를 거친 관절 명령을 USB 시리얼로 전송합니다.

## 포함 내용

- `model/`: 350,000-step ACT 가중치, 설정, 정규화/역정규화 파일
- `src/`, `scripts/`: 카메라, 추론, 안전 필터, Arduino 통신 코드
- `arduino/follower_controller/follower_controller.ino`: 요구되는 Arduino 펌웨어
- `01_SETUP_GPU_PC.cmd`: Python 환경과 CUDA 패키지 설치
- `02_TEST_MODEL_NO_ROBOT.cmd`: 하드웨어를 전혀 사용하지 않는 모델 테스트
- `03_RUN_ROBOT_SAFE.cmd`: 실제 로봇용 보수적 시작 설정
- `MANIFEST_SHA256.txt`: 압축 내부 파일 무결성 목록

## 권장 PC

- Windows 10/11 64비트
- Python 3.11 x64
- NVIDIA GPU 또는 PyTorch XPU를 지원하는 Intel Arc GPU 및 최신 드라이버
- 약 8GB 이상의 여유 디스크
- USB로 연결된 Arduino, 학습 때와 같은 카메라 위치/각도

## 설치 순서

1. ZIP을 영문 경로에 완전히 압축 해제합니다. 예: `C:\YUI_ACT_DEPLOY`
2. NVIDIA 드라이버와 Python 3.11 x64를 설치합니다.
3. `01_SETUP_GPU_PC.cmd`를 실행합니다. NVIDIA CUDA, Intel Arc XPU, CPU 순으로 이 PC에 맞는 장치를 자동 선택하고 설치 마지막에 모델-only 테스트를 실행합니다.
4. `02_TEST_MODEL_NO_ROBOT.cmd`를 한 번 더 실행해 `PASS`를 확인합니다. 이 테스트는 카메라·시리얼·Arduino·로봇을 전혀 사용하지 않습니다.
5. Arduino IDE에서 `arduino/follower_controller/follower_controller.ino`를 업로드합니다. 시리얼 속도는 115200입니다. Arduino Serial Monitor/Plotter는 닫아야 합니다.

## 실제 로봇 전 필수 점검

- 배선 문제와 서보 전원 문제를 먼저 해결합니다.
- J1~J6 순서, 각 관절 0~180도 방향, 홈 자세 `(85, 98, 180, 180, 92, 0)`가 실제 로봇과 일치해야 합니다.
- 카메라는 학습 당시와 같은 위치·각도에 고정하고 대상이 640×480 화면에서 같은 크기와 방향으로 보여야 합니다.
- 로봇 작업 반경을 비우고 즉시 끌 수 있는 하드웨어 전원 차단 장치를 손이 닿는 곳에 둡니다.
- 처음에는 로봇을 바닥 가까운 안전 자세에서 시험합니다.

## 실행

`03_RUN_ROBOT_SAFE.cmd`를 더블클릭하면 Arduino 포트는 AUTO, 카메라는 0번으로 실행됩니다.

다른 포트 또는 카메라를 지정하려면 명령 프롬프트에서 다음처럼 실행합니다.

```bat
03_RUN_ROBOT_SAFE.cmd COM5 1
```

실행 파일은 다음 보수적 제한을 사용합니다.

- action scale: 0.20
- 한 제어 step의 최대 관절 변화: 2도
- 연결 직후 Arduino: ESTOP
- 프로그램 시작 상태: PAUSED

카메라 창 키:

- `ENTER` 또는 `R`: ESTOP 해제 후 모델 제어 시작
- `E`: 즉시 비상정지
- `Q` 또는 `ESC`: 종료
- `H`: 홈 자세 이동

`ENTER` 또는 `R`로 모델 제어를 처음 시작하면 화면 녹화도 자동으로 시작됩니다. `Q` 또는 `ESC`로 종료하면 `recordings/act_run_날짜_시간.mp4`에 자동 저장됩니다. 녹화 중에는 화면 오른쪽 위에 빨간 `REC`와 녹화 시간이 표시됩니다.

처음 실행할 때는 `H`를 누르지 마십시오. 홈 자세와 실제 로봇의 관절 방향을 검증한 후에만 사용하십시오.

## 중요

`model.safetensors`만 따로 복사하면 실행되지 않습니다. `model` 폴더의 JSON 및 processor safetensors 파일이 모두 필요합니다. 학습 데이터, optimizer 파일, 이전 checkpoint는 추론에 필요하지 않습니다.
