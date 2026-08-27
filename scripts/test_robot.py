from __future__ import annotations

import argparse
import time

import _bootstrap  # noqa: F401

from src.config import get_settings
from src.robot import create_robot


def main() -> int:
    parser = argparse.ArgumentParser(description="Print Arduino robot telemetry.")
    parser.add_argument("--port")
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--mock-robot", action="store_true")
    parser.add_argument("--mode", choices=["python_bridge", "arduino_teleop"], default="arduino_teleop")
    args = parser.parse_args()

    settings = get_settings().with_overrides(
        serial_port=args.port,
        mock_robot=True if args.mock_robot else None,
        control_mode=args.mode,
    )
    robot = create_robot(settings)
    robot.connect()
    robot.set_mode(settings.control_mode)
    deadline = time.monotonic() + args.seconds
    try:
        while time.monotonic() < deadline:
            robot.update()
            latest = robot.latest
            if latest:
                print(
                    f"{latest.mode} estop={latest.emergency_stop} "
                    f"state={[round(v, 1) for v in latest.state]} "
                    f"action={[round(v, 1) for v in latest.action]} raw={latest.raw_master_adc}"
                )
            time.sleep(0.2)
    finally:
        robot.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

