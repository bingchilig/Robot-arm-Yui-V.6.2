from __future__ import annotations

import json
import time
from pathlib import Path
from typing import TextIO

import numpy as np

from .config import Settings
from .episode import EpisodePaths
from .image_io import write_image
from .remote_camera import CameraFrame


class Recorder:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.paths: EpisodePaths | None = None
        self._file: TextIO | None = None
        self._recording = False
        self._start_monotonic = 0.0
        self._start_wall = 0.0
        self._frame_index = 0
        self._skipped_frames = 0

    @property
    def is_recording(self) -> bool:
        return self._recording

    @property
    def frame_count(self) -> int:
        return self._frame_index

    @property
    def skipped_frames(self) -> int:
        return self._skipped_frames

    @property
    def duration_s(self) -> float:
        if not self._recording:
            return 0.0
        return time.monotonic() - self._start_monotonic

    def start(self, paths: EpisodePaths) -> None:
        if self._recording:
            raise RuntimeError("Recorder is already recording.")
        self.paths = paths
        paths.images_dir.mkdir(parents=True, exist_ok=False)
        self._file = paths.steps_path.open("w", encoding="utf-8")
        self._recording = True
        self._start_monotonic = time.monotonic()
        self._start_wall = time.time()
        self._frame_index = 0
        self._skipped_frames = 0

    def add(
        self,
        camera_frame: CameraFrame | None,
        state: list[float],
        action: list[float],
        raw_master_adc: list[int] | None,
    ) -> bool:
        if not self._recording or self.paths is None or self._file is None:
            return False
        if camera_frame is None:
            self._skipped_frames += 1
            return False

        now = time.monotonic()
        frame_age = now - camera_frame.timestamp_monotonic
        if frame_age > self.settings.max_frame_age_s:
            self._skipped_frames += 1
            return False

        image_name = f"frame_{self._frame_index:06d}.jpg"
        image_path = self.paths.images_dir / image_name
        self._write_image(image_path, camera_frame.image)

        record = {
            "frame_index": self._frame_index,
            "timestamp": now - self._start_monotonic,
            "monotonic_ns": time.monotonic_ns(),
            "wall_time": self._start_wall + (now - self._start_monotonic),
            "episode_index": self.paths.episode_index,
            "observation.image": str(Path("images") / "front" / image_name),
            "observation.state": [float(v) for v in state],
            "action": [float(v) for v in action],
            "task": self.settings.task,
            "raw_master_adc": raw_master_adc,
            "camera_timestamp": camera_frame.timestamp_monotonic,
            "camera_frame_age": frame_age,
            "camera_sequence": camera_frame.sequence,
        }
        self._file.write(json.dumps(record, ensure_ascii=False) + "\n")
        if self._frame_index % 10 == 0:
            self._file.flush()
        self._frame_index += 1
        return True

    def finish(self) -> EpisodePaths:
        if not self._recording or self.paths is None or self._file is None:
            raise RuntimeError("Recorder is not recording.")
        self._file.flush()
        self._file.close()
        self._file = None
        self._recording = False
        manifest = {
            "episode_index": self.paths.episode_index,
            "task": self.settings.task,
            "recording_hz": self.settings.recording_hz,
            "started_wall_time": self._start_wall,
            "duration_s": time.monotonic() - self._start_monotonic,
            "frames": self._frame_index,
            "skipped_frames": self._skipped_frames,
            "image_key": "observation.images.front",
            "state_definition": "Latest follower command state, because MG90S servos do not provide measured joint feedback.",
            "action_definition": "Follower target joint command produced by the human master arm at this timestep.",
        }
        self.paths.manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return self.paths

    def discard(self) -> EpisodePaths | None:
        paths = self.paths
        if self._file is not None:
            self._file.close()
            self._file = None
        self._recording = False
        self.paths = None
        self._start_monotonic = 0.0
        self._start_wall = 0.0
        self._frame_index = 0
        self._skipped_frames = 0
        return paths

    @staticmethod
    def _write_image(path: Path, image: np.ndarray) -> None:
        write_image(path, image)
