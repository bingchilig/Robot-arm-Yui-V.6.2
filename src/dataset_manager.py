from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any

import numpy as np

from .config import Settings
from .episode import CommitResult, EpisodePaths, ValidationResult
from .image_io import read_image


class DatasetManager:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.root = settings.dataset_root
        self.raw_dir = self.root / "raw"
        self.episodes_dir = self.root / "episodes"
        self.metadata_dir = self.root / "metadata"
        self.cache_dir = self.root / "cache"
        self.logs_dir = self.root / "logs"
        self.tmp_dir = self.root / "tmp"
        self.rejected_dir = self.raw_dir / "rejected"
        self.index_path = self.metadata_dir / "dataset_index.json"
        self._index: dict[str, Any] = {}

    def initialize(self) -> None:
        for path in (
            self.raw_dir,
            self.episodes_dir,
            self.metadata_dir,
            self.cache_dir,
            self.logs_dir,
            self.tmp_dir,
            self.rejected_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)
        self._recover_incomplete_tmp()
        self._index = self._load_or_create_index()
        self._save_index()

    @property
    def next_episode_index(self) -> int:
        existing = []
        for path in self.episodes_dir.glob("episode_*"):
            if path.is_dir():
                try:
                    existing.append(int(path.name.split("_")[-1]))
                except ValueError:
                    continue
        indexed = [int(ep["episode_index"]) for ep in self._index.get("episodes", [])]
        latest = max(existing + indexed, default=0)
        return latest + 1

    @property
    def total_successful_episodes(self) -> int:
        return len(self._index.get("episodes", []))

    @property
    def total_rejected_episodes(self) -> int:
        return int(self._index.get("rejected_episodes", 0))

    @property
    def lerobot_ready_episode_indices(self) -> set[int]:
        return {
            int(record["episode_index"])
            for record in self._index.get("episodes", [])
            if str(record.get("lerobot_status", "")).startswith("READY")
        }

    def begin_episode(self, episode_index: int | None = None) -> EpisodePaths:
        index = episode_index or self.next_episode_index
        tmp_path = self.tmp_dir / f"episode_recording_{index:06d}"
        if tmp_path.exists():
            raise RuntimeError(f"Temporary episode already exists: {tmp_path}")
        tmp_path.mkdir(parents=True)
        return EpisodePaths(
            episode_index=index,
            tmp_dir=tmp_path,
            images_dir=tmp_path / "images" / "front",
            steps_path=tmp_path / "steps.jsonl",
            manifest_path=tmp_path / "episode_manifest.json",
        )

    def discard_episode(self, paths: EpisodePaths | None, reason: str = "discarded") -> None:
        if paths is None:
            return
        if paths.tmp_dir.exists():
            shutil.rmtree(paths.tmp_dir)
        self._index["rejected_episodes"] = self.total_rejected_episodes + 1
        self._index.setdefault("rejections", []).append(
            {"episode_index": paths.episode_index, "reason": reason, "time": time.time()}
        )
        self._save_index()

    def reject_episode(self, paths: EpisodePaths, validation: ValidationResult) -> Path:
        target = self.rejected_dir / f"episode_{paths.episode_index:06d}_{int(time.time())}"
        if paths.tmp_dir.exists():
            shutil.move(str(paths.tmp_dir), str(target))
            (target / "validation_errors.json").write_text(
                json.dumps(
                    {
                        "errors": validation.errors,
                        "warnings": validation.warnings,
                        "stats": validation.stats,
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        self._index["rejected_episodes"] = self.total_rejected_episodes + 1
        self._index.setdefault("rejections", []).append(
            {
                "episode_index": paths.episode_index,
                "reason": "validation_failed",
                "errors": validation.errors,
                "time": time.time(),
            }
        )
        self._save_index()
        return target

    def commit_episode(self, paths: EpisodePaths, validation: ValidationResult) -> CommitResult:
        if not validation.valid:
            raise RuntimeError("Cannot commit an invalid episode.")

        episode_dir = self.episodes_dir / f"episode_{paths.episode_index:06d}"
        if episode_dir.exists():
            raise RuntimeError(f"Refusing to overwrite existing episode: {episode_dir}")

        shutil.move(str(paths.tmp_dir), str(episode_dir))
        lerobot_status = self.append_to_lerobot(episode_dir)

        episode_record = {
            "episode_index": paths.episode_index,
            "episode_name": episode_dir.name,
            "path": str(episode_dir),
            "frames": validation.stats.get("frames", 0),
            "duration_s": validation.stats.get("duration_s", 0.0),
            "fps": validation.stats.get("fps", 0.0),
            "task": self.settings.task,
            "created_wall_time": time.time(),
            "validation": {
                "warnings": validation.warnings,
                "stats": validation.stats,
            },
            "lerobot_status": lerobot_status,
        }
        metadata_path = self.metadata_dir / f"episode_{paths.episode_index:06d}.json"
        metadata_path.write_text(json.dumps(episode_record, indent=2, ensure_ascii=False), encoding="utf-8")

        self._index.setdefault("episodes", []).append(episode_record)
        self._index["last_episode_index"] = paths.episode_index
        self._save_index()
        return CommitResult(paths.episode_index, episode_dir, metadata_path, lerobot_status, validation)

    def append_to_lerobot(self, episode_dir: Path) -> str:
        if not self.settings.lerobot_enabled:
            return "DISABLED"
        try:
            dataset = self._open_lerobot_dataset(episode_dir)
            for frame in self._iter_lerobot_frames(episode_dir):
                dataset.add_frame(frame)
            dataset.save_episode()
            dataset.finalize()
            return "READY"
        except ImportError:
            return "NOT_READY: lerobot is not installed"
        except Exception as exc:
            log_path = self.logs_dir / f"lerobot_append_error_{int(time.time())}.log"
            log_path.write_text(str(exc), encoding="utf-8")
            return f"NOT_READY: {exc}"

    def set_lerobot_status(self, episode_index: int, status: str) -> None:
        episode_record = next(
            (
                episode
                for episode in self._index.get("episodes", [])
                if int(episode.get("episode_index", -1)) == episode_index
            ),
            None,
        )
        if episode_record is None:
            raise RuntimeError(f"Episode {episode_index} is missing from dataset_index.json.")

        episode_record["lerobot_status"] = status
        metadata_path = self.metadata_dir / f"episode_{episode_index:06d}.json"
        if metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["lerobot_status"] = status
            metadata_path.write_text(
                json.dumps(metadata, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        self._save_index()

    def summary(self) -> dict[str, Any]:
        episodes = self._index.get("episodes", [])
        total_frames = sum(int(ep.get("frames", 0)) for ep in episodes)
        durations = [float(ep.get("duration_s", 0.0)) for ep in episodes if ep.get("duration_s")]
        fps_values = [float(ep.get("fps", 0.0)) for ep in episodes if ep.get("fps")]
        latest_lerobot = episodes[-1].get("lerobot_status", "NOT_READY") if episodes else "NOT_READY"
        return {
            "total_successful_episodes": len(episodes),
            "total_rejected_episodes": self.total_rejected_episodes,
            "total_frames": total_frames,
            "average_duration_s": sum(durations) / len(durations) if durations else 0.0,
            "average_recording_fps": sum(fps_values) / len(fps_values) if fps_values else 0.0,
            "dataset_path": str(self.root),
            "lerobot_status": "READY" if str(latest_lerobot).startswith("READY") else "NOT_READY",
        }

    def _open_lerobot_dataset(self, episode_dir: Path):
        try:
            from lerobot.datasets import LeRobotDataset  # type: ignore
        except ImportError:
            from lerobot.datasets.lerobot_dataset import LeRobotDataset  # type: ignore

        image_shape = self._first_image_shape(episode_dir)
        if image_shape is None:
            raise RuntimeError("Cannot infer image shape for LeRobot export.")
        height, width, channels = image_shape
        dtype = "video" if self.settings.lerobot_use_videos else "image"
        features = {
            "observation.images.front": {
                "dtype": dtype,
                "shape": (height, width, channels),
                "names": ["height", "width", "channels"],
            },
            "observation.state": {
                "dtype": "float32",
                "shape": (6,),
                "names": list(self.settings.joint_names),
            },
            "action": {
                "dtype": "float32",
                "shape": (6,),
                "names": list(self.settings.joint_names),
            },
        }
        info_path = self.settings.lerobot_root / "meta" / "info.json"
        if info_path.exists():
            dataset = LeRobotDataset(
                repo_id=self.settings.lerobot_repo_id,
                root=self.settings.lerobot_root,
                streaming_encoding=self.settings.lerobot_streaming_encoding,
            )
            if self.settings.lerobot_image_writer_threads:
                dataset.start_image_writer(
                    num_processes=0,
                    num_threads=self.settings.lerobot_image_writer_threads,
                )
            return dataset
        self._prepare_lerobot_root_for_create()
        return LeRobotDataset.create(
            repo_id=self.settings.lerobot_repo_id,
            fps=self.settings.recording_hz,
            features=features,
            root=self.settings.lerobot_root,
            robot_type="mg90s_6dof_master_follower",
            use_videos=self.settings.lerobot_use_videos,
            image_writer_threads=self.settings.lerobot_image_writer_threads,
            streaming_encoding=self.settings.lerobot_streaming_encoding,
        )

    def _prepare_lerobot_root_for_create(self) -> None:
        root = self.settings.lerobot_root
        if not root.exists():
            return
        if not any(root.iterdir()):
            root.rmdir()
            return
        raise RuntimeError(
            f"LeRobot root exists without meta/info.json: {root}. "
            "Move or delete that directory before creating a new LeRobot dataset."
        )

    def _iter_lerobot_frames(self, episode_dir: Path):
        try:
            import cv2  # type: ignore
        except ImportError as exc:
            raise RuntimeError("opencv-python is required for LeRobot image export.") from exc

        with (episode_dir / "steps.jsonl").open("r", encoding="utf-8") as file:
            for line in file:
                step = json.loads(line)
                image_path = episode_dir / step["observation.image"]
                bgr = read_image(image_path)
                if bgr is None:
                    raise RuntimeError(f"Failed to read image for LeRobot export: {image_path}")
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                yield {
                    "observation.images.front": rgb,
                    "observation.state": np.asarray(step["observation.state"], dtype=np.float32),
                    "action": np.asarray(step["action"], dtype=np.float32),
                    "task": step.get("task", self.settings.task),
                }

    def _first_image_shape(self, episode_dir: Path) -> tuple[int, int, int] | None:
        try:
            import cv2  # type: ignore
        except ImportError:
            return None
        first = next((episode_dir / "images" / "front").glob("*.jpg"), None)
        if first is None:
            return None
        image = read_image(first)
        if image is None:
            return None
        height, width, channels = image.shape
        return int(height), int(width), int(channels)

    def _load_or_create_index(self) -> dict[str, Any]:
        if self.index_path.exists():
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        episodes = []
        for metadata_path in sorted(self.metadata_dir.glob("episode_*.json")):
            try:
                episodes.append(json.loads(metadata_path.read_text(encoding="utf-8")))
            except json.JSONDecodeError:
                continue
        return {
            "dataset_name": self.settings.dataset_name,
            "task": self.settings.task,
            "created_wall_time": time.time(),
            "last_episode_index": max([int(ep["episode_index"]) for ep in episodes], default=0),
            "episodes": episodes,
            "rejected_episodes": 0,
            "rejections": [],
        }

    def _save_index(self) -> None:
        self.index_path.write_text(json.dumps(self._index, indent=2, ensure_ascii=False), encoding="utf-8")

    def _recover_incomplete_tmp(self) -> None:
        leftovers = [path for path in self.tmp_dir.glob("episode_recording_*") if path.is_dir()]
        if not leftovers:
            return
        recovery_root = self.raw_dir / "incomplete" / str(int(time.time()))
        recovery_root.mkdir(parents=True, exist_ok=True)
        for path in leftovers:
            shutil.move(str(path), str(recovery_root / path.name))
