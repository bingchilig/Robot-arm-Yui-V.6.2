from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Iterable

from .config import Settings
from .episode import EpisodePaths, ValidationResult
from .image_io import read_image


class DatasetValidator:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def validate(self, paths: EpisodePaths | Path) -> ValidationResult:
        episode_dir = paths.tmp_dir if isinstance(paths, EpisodePaths) else paths
        steps_path = paths.steps_path if isinstance(paths, EpisodePaths) else episode_dir / "steps.jsonl"
        errors: list[str] = []
        warnings: list[str] = []

        if not steps_path.exists():
            return ValidationResult(False, [f"Missing steps file: {steps_path}"], warnings, {})

        steps = list(self._read_steps(steps_path, errors))
        if not steps:
            errors.append("Episode has no valid timesteps.")
            return ValidationResult(False, errors, warnings, {"frames": 0})

        timestamps: list[float] = []
        frame_ages: list[float] = []
        image_shape: tuple[int, int, int] | None = None
        image_decode_failures = 0
        joint_violations = 0

        for step in steps:
            image_rel = step.get("observation.image")
            image_path = episode_dir / str(image_rel)
            if not image_path.exists():
                errors.append(f"Missing image: {image_rel}")
            else:
                shape = self._decode_shape(image_path)
                if shape is None:
                    image_decode_failures += 1
                elif image_shape is None:
                    image_shape = shape

            state = step.get("observation.state")
            action = step.get("action")
            if not self._valid_vector(state):
                errors.append(f"Invalid state at frame {step.get('frame_index')}: {state}")
            if not self._valid_vector(action):
                errors.append(f"Invalid action at frame {step.get('frame_index')}: {action}")
            if self._valid_vector(state) and self._violates_joint_limits(state):
                joint_violations += 1
            if self._valid_vector(action) and self._violates_joint_limits(action):
                joint_violations += 1

            timestamp = step.get("timestamp")
            if isinstance(timestamp, (int, float)) and math.isfinite(float(timestamp)):
                timestamps.append(float(timestamp))
            else:
                errors.append(f"Invalid timestamp at frame {step.get('frame_index')}: {timestamp}")

            age = step.get("camera_frame_age")
            if isinstance(age, (int, float)) and math.isfinite(float(age)):
                frame_ages.append(float(age))

        if image_decode_failures:
            errors.append(f"Image decode failures: {image_decode_failures}")
        if joint_violations:
            errors.append(f"Joint limit violations: {joint_violations}")

        for prev, cur in zip(timestamps, timestamps[1:]):
            if cur <= prev:
                errors.append("Timestamp reversal or duplicate detected.")
                break

        duration = timestamps[-1] - timestamps[0] if len(timestamps) >= 2 else 0.0
        if duration < self.settings.min_episode_seconds:
            errors.append(
                f"Episode too short: {duration:.2f}s < {self.settings.min_episode_seconds:.2f}s."
            )

        fps = (len(timestamps) - 1) / duration if duration > 0 and len(timestamps) > 1 else 0.0
        min_fps = self.settings.recording_hz * self.settings.min_recording_fps_ratio
        max_fps = self.settings.recording_hz * self.settings.max_recording_fps_ratio
        if fps and fps < min_fps:
            errors.append(f"Abnormal low recording FPS: {fps:.2f} < {min_fps:.2f}.")
        if fps and fps > max_fps:
            warnings.append(f"Recording FPS is higher than expected: {fps:.2f} > {max_fps:.2f}.")

        stale_frames = sum(age > self.settings.max_frame_age_s for age in frame_ages)
        if stale_frames:
            errors.append(f"Stale camera frames detected: {stale_frames}")

        stats = {
            "frames": len(steps),
            "duration_s": duration,
            "fps": fps,
            "image_shape": image_shape,
            "max_frame_age_s": max(frame_ages) if frame_ages else None,
            "avg_frame_age_s": sum(frame_ages) / len(frame_ages) if frame_ages else None,
        }
        return ValidationResult(valid=not errors, errors=errors, warnings=warnings, stats=stats)

    @staticmethod
    def _read_steps(path: Path, errors: list[str]) -> Iterable[dict]:
        with path.open("r", encoding="utf-8") as file:
            for line_no, line in enumerate(file, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as exc:
                    errors.append(f"Invalid JSON at line {line_no}: {exc}")

    @staticmethod
    def _decode_shape(path: Path) -> tuple[int, int, int] | None:
        image = read_image(path)
        if image is None:
            return None
        height, width, channels = image.shape
        return int(height), int(width), int(channels)

    @staticmethod
    def _valid_vector(value: object) -> bool:
        if not isinstance(value, list) or len(value) != 6:
            return False
        return all(isinstance(v, (int, float)) and math.isfinite(float(v)) for v in value)

    def _violates_joint_limits(self, values: list[float]) -> bool:
        for i, value in enumerate(values):
            if value < self.settings.joint_limits_min[i] or value > self.settings.joint_limits_max[i]:
                return True
        return False
