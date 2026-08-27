from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    return default if value in (None, "") else float(value)


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    return default if value in (None, "") else int(value)


@dataclass(frozen=True)
class Settings:
    project_root: Path = PROJECT_ROOT

    dataset_name: str = os.getenv("ROBOT_DATASET_NAME", "pick_place_dataset")
    task: str = os.getenv("ROBOT_TASK", "pick and place the object")
    recording_hz: int = _env_int("ROBOT_RECORDING_HZ", 20)
    control_hz: int = _env_int("ROBOT_CONTROL_HZ", 50)
    inference_hz: int = _env_int("ROBOT_INFERENCE_HZ", 20)

    serial_port: str = os.getenv("ROBOT_SERIAL_PORT", "AUTO")
    serial_baudrate: int = _env_int("ROBOT_SERIAL_BAUDRATE", 115200)
    serial_timeout_s: float = _env_float("ROBOT_SERIAL_TIMEOUT_S", 0.05)

    camera_source: str = os.getenv("CAMERA_SOURCE", os.getenv("ROBOT_CAMERA_SOURCE", ""))
    camera_width: int | None = None
    camera_height: int | None = None
    camera_stale_timeout_s: float = _env_float("ROBOT_CAMERA_STALE_TIMEOUT_S", 0.35)
    camera_reconnect_interval_s: float = _env_float("ROBOT_CAMERA_RECONNECT_INTERVAL_S", 1.0)

    # During demonstrations the Arduino keeps the proven master -> follower loop.
    # Python observes telemetry and records it without taking over servo control.
    control_mode: str = os.getenv("ROBOT_CONTROL_MODE", "arduino_teleop")
    mock_robot: bool = _env_bool("ROBOT_MOCK", False)
    mock_camera: bool = _env_bool("ROBOT_MOCK_CAMERA", False)

    joint_names: tuple[str, ...] = ("J1", "J2", "J3", "J4", "J5", "J6")
    joint_limits_min: tuple[float, ...] = (0, 0, 0, 0, 0, 0)
    joint_limits_max: tuple[float, ...] = (180, 180, 180, 180, 180, 180)
    home_pose: tuple[float, ...] = (85, 98, 180, 180, 92, 0)
    max_delta_per_step: float = _env_float("ROBOT_MAX_DELTA_PER_STEP", 8.0)
    inference_action_scale: float = _env_float("ROBOT_INFERENCE_ACTION_SCALE", 1.0)

    min_episode_seconds: float = _env_float("ROBOT_MIN_EPISODE_SECONDS", 1.0)
    max_frame_age_s: float = _env_float("ROBOT_MAX_FRAME_AGE_S", 0.35)
    min_recording_fps_ratio: float = _env_float("ROBOT_MIN_FPS_RATIO", 0.65)
    max_recording_fps_ratio: float = _env_float("ROBOT_MAX_FPS_RATIO", 1.35)

    lerobot_enabled: bool = _env_bool("LEROBOT_ENABLED", True)
    lerobot_repo_id: str = os.getenv("LEROBOT_REPO_ID", "local/pick_place_dataset")
    lerobot_use_videos: bool = _env_bool("LEROBOT_USE_VIDEOS", True)
    lerobot_streaming_encoding: bool = _env_bool("LEROBOT_STREAMING_ENCODING", False)
    lerobot_image_writer_threads: int = _env_int("LEROBOT_IMAGE_WRITER_THREADS", 2)

    policy_path: str = os.getenv("ROBOT_POLICY_PATH", "")
    device: str = os.getenv("ROBOT_DEVICE", "cpu")

    @property
    def dataset_root(self) -> Path:
        return self.project_root / "data" / self.dataset_name

    @property
    def lerobot_root(self) -> Path:
        return self.dataset_root / "lerobot"

    @property
    def logs_root(self) -> Path:
        return self.project_root / "logs"

    @property
    def models_root(self) -> Path:
        return self.project_root / "models"

    def with_overrides(self, **kwargs: object) -> "Settings":
        return replace(self, **{k: v for k, v in kwargs.items() if v is not None})


def get_settings() -> Settings:
    return Settings()
