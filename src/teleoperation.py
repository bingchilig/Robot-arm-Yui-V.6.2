from __future__ import annotations

from dataclasses import dataclass

from .config import Settings
from .robot import MockRobot, RobotInterface
from .safety import SafetyFilter


@dataclass
class TeleopSample:
    state: list[float]
    action: list[float]
    raw_master_adc: list[int] | None


class TeleoperationController:
    def __init__(self, settings: Settings, safety: SafetyFilter) -> None:
        self.settings = settings
        self.safety = safety

    def configure_robot(self, robot: RobotInterface | MockRobot) -> None:
        robot.set_mode(self.settings.control_mode)

    def step(self, robot: RobotInterface | MockRobot) -> TeleopSample:
        robot.update()
        state = robot.get_state()
        human_action = robot.get_human_action()
        raw_master_adc = robot.get_raw_master_adc()

        if self.settings.control_mode.lower() in {"python_bridge", "serial"}:
            filtered_action = self.safety.filter_action(human_action, current_state=state)
            robot.send_action(filtered_action)
            action = filtered_action
        else:
            self.safety.reset(human_action)
            action = human_action

        return TeleopSample(state=state, action=action, raw_master_adc=raw_master_adc)

