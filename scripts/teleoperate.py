from __future__ import annotations

import argparse
import time

import _bootstrap  # noqa: F401

from src.config import get_settings
from src.robot import create_robot
from src.safety import SafetyFilter
from src.teleoperation import TeleoperationController


def main() -> int:
    parser = argparse.ArgumentParser(description="Run teleoperation without recording.")
    parser.add_argument("--port")
    parser.add_argument("--mock-robot", action="store_true")
    parser.add_argument("--control-mode", choices=["python_bridge", "arduino_teleop"], default="python_bridge")
    args = parser.parse_args()

    settings = get_settings().with_overrides(
        serial_port=args.port,
        mock_robot=True if args.mock_robot else None,
        control_mode=args.control_mode,
    )
    robot = create_robot(settings)
    safety = SafetyFilter(settings)
    teleop = TeleoperationController(settings, safety)
    robot.connect()
    teleop.configure_robot(robot)
    print("Teleoperation running. Ctrl+C to stop.")
    try:
        while True:
            sample = teleop.step(robot)
            print(f"state={[round(v, 1) for v in sample.state]} action={[round(v, 1) for v in sample.action]}")
            time.sleep(1.0 / max(settings.control_hz, 1))
    except KeyboardInterrupt:
        print("Stopping teleoperation.")
    finally:
        robot.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

