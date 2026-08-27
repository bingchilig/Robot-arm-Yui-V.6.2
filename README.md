# 6-Axis Teleoperation Imitation Dataset Recorder

이 프로젝트는 Arduino 기반 6축 마스터암 + MG90S 팔로워암 텔레오퍼레이션 시스템에 자동 imitation learning 데이터 수집 레이어를 추가합니다.

핵심 UX는 다음 두 키입니다.

- `SPACE`: demonstration 시작
- `ENTER`: 성공한 demonstration 저장

파일명, episode 번호, 이미지 저장, state/action 저장, metadata, 검증, LeRobot append는 프로그램이 자동 처리합니다.

## 기존 코드 분석 요약

기존 정상 동작 텔레오퍼레이션 스케치는 [Master_Follow Teleoperation/sketch_aug22b.ino](Master_Follow%20Teleoperation/sketch_aug22b.ino)에 보존되어 있습니다.

- Master potentiometer pins: `A0, A1, A2, A3, A4, A5`
- Follower servo pins by joint: `J1=10, J2=5, J3=6, J4=9, J5=3, J6=11`
- Baudrate: `115200`
- Servo range: `0..180`
- Filter: median read + low-pass `FILTER_ALPHA=0.10`
- Deadband: `3 deg`
- Control interval: `20 ms`
- Pot calibration:
  - `potMin = [0, 2, 0, 0, 0, 0]`
  - `potMax = [1002, 990, 1017, 1022, 1022, 1022]`
- Joint direction:
  - `J1=false, J2=true, J3=false, J4=false, J5=false, J6=false`

원본 스케치는 수정하지 않았습니다. 새 firmware는 [arduino/follower_controller/follower_controller.ino](arduino/follower_controller/follower_controller.ino)에 있습니다.

## 새 시스템 구조

```text
Remote Camera
      |
      v
Python recorder/control loop
      |
      +-- camera image
      +-- follower command state
      +-- human target action
      +-- timestamp
      |
      v
Automatic dataset
```

데이터 수집 기본 모드는 `python_bridge`입니다.

```text
Master Arm -> Arduino telemetry -> Python -> safety filter -> Arduino servo command -> Follower Arm
```

새 firmware는 전원만 켜면 standalone `TELEOP` 모드로도 동작하므로 기존 방식도 유지됩니다. 녹화 스크립트에서 `--control-mode arduino_teleop`을 주면 Arduino 내부 텔레오퍼레이션을 유지하면서 Python은 telemetry만 기록합니다.

## State / Action 정의

MG90S는 실제 위치 feedback이 없으므로 학습 데이터의 의미를 다음처럼 고정합니다.

- `observation.state`: follower가 마지막으로 받은 command state
- `action`: 현재 timestep에서 마스터암이 만든 follower target joint command
- `raw_master_adc`: 디버깅용 optional raw potentiometer 값

예:

```json
{
  "observation.state": [90, 45, 110, 85, 90, 20],
  "action": [91, 46, 111, 85, 90, 22]
}
```

## 설치

```bash
pip install -r requirements.txt
```

LeRobot 없이 raw dataset만 먼저 확인하려면 `--disable-lerobot`을 사용하세요.

## Arduino firmware

1. Arduino IDE에서 [arduino/follower_controller/follower_controller.ino](arduino/follower_controller/follower_controller.ino)를 엽니다.
2. Arduino UNO에 업로드합니다.
3. 전원만 켜면 기존처럼 master -> follower teleop이 동작합니다.
4. Python이 연결되면 `MODE SERIAL` 명령으로 Python bridge / inference 모드가 됩니다.

Telemetry line format:

```text
TEL,millis,mode,estop,rawJ1..rawJ6,stateJ1..stateJ6,actionJ1..actionJ6
```

## 원격 카메라 설정

USB camera를 가정하지 않습니다. RTSP, HTTP, MJPEG, IP camera URL처럼 OpenCV `VideoCapture`가 열 수 있는 source를 넣습니다.

실제 연결 확인 절차는 [docs/실행_가이드.md](docs/실행_가이드.md)에 자세히 적어두었습니다.

환경 변수:

```bash
set CAMERA_SOURCE=rtsp://user:pass@192.168.0.10:554/stream1
set ROBOT_SERIAL_PORT=COM3
```

또는 CLI:

```bash
python scripts/record_dataset.py --camera-source "rtsp://..." --port COM3
```

## 데이터 수집

```bash
python scripts/record_dataset.py
```

키:

- `ENTER` 또는 `SPACE`: READY/HOLD 상태에서 새 demonstration 시작
- `ENTER` 또는 `SPACE`: 기록 중인 demonstration 검증 후 저장
- `D`: 현재 demonstration 폐기하고 teleoperation만 계속
- `BACKSPACE`: 현재 demonstration 완전 폐기 후 home hold
- `5` 또는 `E`: 현재 demonstration 완전 폐기 후 현재 자세 emergency hold
- `H`: 현재 demonstration 폐기 후 home hold
- `R`: 기록하지 않고 teleoperation만 재개
- `Q` 또는 `ESC`: 종료

Home pose는 `J1=85, J2=98, J3=180, J4=180, J5=92, J6=0`입니다.
`BACKSPACE`, `5`, `E`, `H` 이후에는 데이터가 기록되지 않으며 `ENTER`를 누르면 추종 재개와 함께 새 demonstration 기록을 시작합니다.

첫 ACT 데이터셋은 성공 demonstration 50개를 목표로 수집합니다. 첫 학습 결과를 확인한 뒤 실패하는 구간을 10~20개씩 추가하고, 물체 위치와 접근 방향 변화가 필요하면 최종 100~300개로 확장합니다.

저장 구조:

```text
data/
  pick_place_dataset/
    raw/
    episodes/
      episode_000001/
        images/front/frame_000000.jpg
        steps.jsonl
        episode_manifest.json
    metadata/
      dataset_index.json
      episode_000001.json
    cache/
    logs/
    tmp/
    lerobot/
```

프로그램을 다시 실행하면 기존 `episode_XXXXXX`를 스캔해서 다음 번호부터 이어서 저장합니다. 기존 episode는 덮어쓰지 않습니다.

## 검증 항목

`ENTER` 후 자동 검사합니다.

- image missing / decode failure
- state/action dimension != 6
- NaN / Inf
- joint limit violation
- timestamp reversal
- 너무 짧은 episode
- 비정상 recording FPS
- stale camera frame

검증 실패 episode는 completed dataset에 들어가지 않고 `data/pick_place_dataset/raw/rejected/`로 이동합니다.

## 테스트 순서

하드웨어 없이 UI/저장 흐름만 확인:

```bash
python scripts/record_dataset.py --mock-robot --mock-camera --disable-lerobot
```

카메라만 확인:

```bash
python scripts/test_remote_camera.py --camera-source 1
```

IP/포트 번호부터 확인:

```bash
python scripts/check_camera_connection.py --host 192.168.0.20 --port 554 --scheme rtsp --path /stream1 --preview
```

Iriun Webcam처럼 PC에 가상 웹캠으로 잡히는 경우:

```bash
python scripts/list_cameras.py --preview --save-snapshots
python scripts/check_camera_connection.py --index 1 --preview
python scripts/record_dataset.py --port COM13 --camera-source 1 --disable-lerobot
```

Arduino telemetry 확인:

```bash
python scripts/test_robot.py --port COM3
```

녹화 없이 Python bridge teleop만 확인:

```bash
python scripts/teleoperate.py --port COM3 --control-mode python_bridge
```

데이터셋 재검사:

```bash
python scripts/check_dataset.py
```

## ACT 학습

USB로 옮긴 RTX 4060 PC의 최초 설정은 [docs/GPU_PC_학습_설정.md](docs/GPU_PC_학습_설정.md)를 따릅니다.

`--disable-lerobot`으로 저장한 기존 raw episode는 한 번만 변환합니다.
아래 예시는 너무 짧은 episode 15를 제외하며, 원본 episode는 삭제하지 않습니다.

```bash
python scripts/export_lerobot.py --exclude 15
```

변환이 끝나고 LeRobot dataset이 `READY` 상태라면:

```bash
python scripts/train_act.py --device cuda --batch-size 10 --steps 25000
```

실행 전 명령만 확인:

```bash
python scripts/train_act.py --dry-run
```

## Inference

학습 완료 후 단계별 안전 테스트는 [docs/모델_테스트_가이드.md](docs/모델_테스트_가이드.md)를 따릅니다.

Inference에서는 마스터암을 사용하지 않습니다.

```text
Remote Camera + Follower State -> ACT -> Safety Filter -> Arduino -> Follower Arm
```

Dry-run:

```bash
python scripts/run_inference.py --dry-run --policy-path models/act_pick_place/checkpoints/last/pretrained_model --port COM3 --camera-source "rtsp://..."
```

실제 servo 구동:

```bash
python scripts/run_inference.py --policy-path models/act_pick_place/checkpoints/last/pretrained_model --port COM3 --camera-source "rtsp://..."
```

초기에는 작은 action scale로 시작할 수 있습니다.

```bash
python scripts/run_inference.py --action-scale 0.25 --policy-path ... --port COM3 --camera-source "rtsp://..."
```

## 주요 파일 역할

- [src/config.py](src/config.py): recording rate, camera source, serial, limits, LeRobot 설정
- [src/serial_interface.py](src/serial_interface.py): Arduino serial reader/writer
- [src/robot.py](src/robot.py): telemetry parsing, action/home/estop commands
- [src/remote_camera.py](src/remote_camera.py): network camera latest-frame buffer and reconnect
- [src/teleoperation.py](src/teleoperation.py): Python bridge teleop loop
- [src/recorder.py](src/recorder.py): image + timestep streaming writer
- [src/dataset_manager.py](src/dataset_manager.py): episode numbering, tmp/commit/reject, metadata, LeRobot append
- [src/dataset_validator.py](src/dataset_validator.py): automatic episode validation
- [src/safety.py](src/safety.py): joint limits, max delta, NaN rejection, emergency state
- [src/act_policy.py](src/act_policy.py): ACT policy inference wrapper
