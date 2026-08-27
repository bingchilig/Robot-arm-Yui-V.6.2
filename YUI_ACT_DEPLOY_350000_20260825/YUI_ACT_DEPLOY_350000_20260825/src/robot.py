from __future__ import annotations

import math
import time
from dataclasses import dataclass

from .config import Settings
from .serial_interface import SerialConfig, SerialInterface


@dataclass
class RobotTelemetry:
    received_monotonic: float
    arduino_millis: int
    mode: str
    emergency_stop: bool
    raw_master_adc: list[int]
    state: list[float]
    action: list[float]
    raw_line: str = ""


def parse_telemetry_line(line: str) -> RobotTelemetry | None:
    if not line.startswith("TEL,"):
        return None
    parts = line.split(",")
    expected = 4 + 6 + 6 + 6
    if len(parts) != expected:
        return None
    try:
        arduino_millis = int(parts[1])
        mode = parts[2]
        emergency_stop = bool(int(parts[3]))
        raw = [int(v) for v in parts[4:10]]
        state = [float(v) for v in parts[10:16]]
        action = [float(v) for v in parts[16:22]]
    except ValueError:
        return None
    return RobotTelemetry(
        received_monotonic=time.monotonic(),
        arduino_millis=arduino_millis,
        mode=mode,
        emergency_stop=emergency_stop,
        raw_master_adc=raw,
        state=state,
        action=action,
        raw_line=line,
    )


class RobotInterface:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.serial = SerialInterface(
            SerialConfig(
                port=settings.serial_port,
                baudrate=settings.serial_baudrate,
                timeout_s=settings.serial_timeout_s,
            )
        )
        self.latest: RobotTelemetry | None = None
        self.last_messages: list[str] = []

    @property
    def is_connected(self) -> bool:
        return self.serial.is_connected

    def connect(self, *, start_stopped: bool = False) -> None:
        self.serial.connect()
        if start_stopped:
            self.emergency_stop()
        else:
            self.resume()
        deadline = time.monotonic() + 4.0
        while time.monotonic() < deadline and self.latest is None:
            self.update()
            time.sleep(0.02)
        if self.latest is None:
            messages = ", ".join(self.last_messages[-3:]) or "no serial lines received"
            legacy_hint = ""
            if any("P     = STATUS" in message or "MASTER -> FOLLOWER TELEOP" in message for message in self.last_messages):
                legacy_hint = (
                    " Detected the legacy Master_Follow Teleoperation firmware; "
                    "it controls the arm but does not stream TEL telemetry."
                )
            self.close()
            raise RuntimeError(
                "Arduino connected on the serial port, but no TEL telemetry was received. "
                + legacy_hint
                + " "
                "Upload arduino/follower_controller/follower_controller.ino at 115200 baud "
                "and close the Arduino Serial Monitor/Plotter. "
                f"Last serial messages: {messages}"
            )

    def close(self) -> None:
        self.serial.close()

    def update(self) -> None:
        for line in self.serial.read_available():
            telemetry = parse_telemetry_line(line)
            if telemetry is not None:
                self.latest = telemetry
            else:
                self.last_messages.append(line)
                self.last_messages = self.last_messages[-20:]

    def get_state(self) -> list[float]:
        self.update()
        if self.latest is None:
            return list(self.settings.home_pose)
        return list(self.latest.state)

    def get_human_action(self) -> list[float]:
        self.update()
        if self.latest is None:
            return self.get_state()
        return list(self.latest.action)

    def get_raw_master_adc(self) -> list[int] | None:
        self.update()
        return None if self.latest is None else list(self.latest.raw_master_adc)

    def set_mode(self, mode: str) -> None:
        normalized = mode.strip().lower()
        if normalized in {"python_bridge", "serial", "inference"}:
            self.serial.write_line("MODE SERIAL")
        elif normalized in {"arduino_teleop", "teleop"}:
            self.serial.write_line("MODE TELEOP")
        else:
            raise ValueError(f"Unknown robot mode: {mode}")

    def send_action(self, action: list[float] | tuple[float, ...]) -> None:
        if len(action) != 6:
            raise ValueError("send_action expects 6 joint values.")
        values = [str(int(round(v))) for v in action]
        self.serial.write_line("CMD " + ",".join(values))

    def home(self) -> None:
        self.serial.write_line("HOME")

    def emergency_stop(self) -> None:
        self.serial.write_line("ESTOP")

    def resume(self) -> None:
        self.serial.write_line("RESUME")


class MockRobot:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.latest: RobotTelemetry | None = None
        self._start = time.monotonic()
        self._state = list(settings.home_pose)
        self._action = list(settings.home_pose)
        self._mode = "MOCK"
        self._emergency = False

    @property
    def is_connected(self) -> bool:
        return True

    def connect(self, *, start_stopped: bool = False) -> None:
        self._emergency = start_stopped
        self.update()

    def close(self) -> None:
        return None

    def update(self) -> None:
        now = time.monotonic()
        t = now - self._start
        self._action = [
            self.settings.home_pose[i] + 25.0 * math.sin(t * 0.7 + i * 0.6)
            for i in range(6)
        ]
        self._state = [self._state[i] + 0.25 * (self._action[i] - self._state[i]) for i in range(6)]
        self.latest = RobotTelemetry(
            received_monotonic=now,
            arduino_millis=int(t * 1000),
            mode=self._mode,
            emergency_stop=self._emergency,
            raw_master_adc=[512] * 6,
            state=list(self._state),
            action=list(self._action),
            raw_line="MOCK",
        )

    def get_state(self) -> list[float]:
        self.update()
        return list(self._state)

    def get_human_action(self) -> list[float]:
        self.update()
        return list(self._action)

    def get_raw_master_adc(self) -> list[int] | None:
        return [512] * 6

    def set_mode(self, mode: str) -> None:
        self._mode = mode.upper()

    def send_action(self, action: list[float] | tuple[float, ...]) -> None:
        self._action = list(action)

    def home(self) -> None:
        self._action = list(self.settings.home_pose)

    def emergency_stop(self) -> None:
        self._emergency = True

    def resume(self) -> None:
        self._emergency = False


def create_robot(settings: Settings) -> RobotInterface | MockRobot:
    return MockRobot(settings) if settings.mock_robot else RobotInterface(settings)
