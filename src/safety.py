from __future__ import annotations

import math
from dataclasses import dataclass

from .config import Settings


@dataclass
class SafetyState:
    emergency_stop: bool = False
    last_action: list[float] | None = None


class SafetyFilter:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.state = SafetyState()

    def reset(self, action: list[float] | tuple[float, ...] | None = None) -> None:
        self.state.emergency_stop = False
        self.state.last_action = list(action) if action is not None else None

    def emergency_stop(self) -> None:
        self.state.emergency_stop = True

    def validate_vector(self, action: list[float] | tuple[float, ...]) -> list[float]:
        if len(action) != 6:
            raise ValueError(f"Expected 6 joint values, got {len(action)}.")
        values = [float(v) for v in action]
        if any(not math.isfinite(v) for v in values):
            raise ValueError("Action contains NaN or Inf.")
        return values

    def filter_action(
        self,
        action: list[float] | tuple[float, ...],
        current_state: list[float] | tuple[float, ...] | None = None,
        scale: float = 1.0,
    ) -> list[float]:
        if self.state.emergency_stop:
            raise RuntimeError("Emergency stop is active.")

        values = self.validate_vector(action)
        if current_state is not None and scale != 1.0:
            base = self.validate_vector(current_state)
            values = [base[i] + (values[i] - base[i]) * scale for i in range(6)]

        limited = []
        for i, value in enumerate(values):
            lo = self.settings.joint_limits_min[i]
            hi = self.settings.joint_limits_max[i]
            limited.append(min(max(value, lo), hi))

        previous = self.state.last_action
        if previous is None and current_state is not None:
            previous = self.validate_vector(current_state)

        if previous is not None:
            clipped = []
            max_delta = self.settings.max_delta_per_step
            for i, value in enumerate(limited):
                delta = value - previous[i]
                if delta > max_delta:
                    value = previous[i] + max_delta
                elif delta < -max_delta:
                    value = previous[i] - max_delta
                clipped.append(value)
            limited = clipped

        self.state.last_action = list(limited)
        return limited

