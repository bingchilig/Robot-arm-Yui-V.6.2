from __future__ import annotations

import shutil
import sys

import _bootstrap  # noqa: F401

from src.config import get_settings


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


def main() -> int:
    if sys.version_info[:2] != (3, 11):
        fail(f"Python 3.11 is required for this tested setup. Current: {sys.version.split()[0]}")

    try:
        import torch
    except ImportError:
        fail("PyTorch is not installed.")

    try:
        import lerobot
        from lerobot.datasets.lerobot_dataset import LeRobotDataset
    except ImportError:
        fail("LeRobot is not installed.")

    print(f"Python:   {sys.version.split()[0]}")
    print(f"PyTorch:  {torch.__version__}")
    print(f"LeRobot:  {getattr(lerobot, '__version__', 'unknown')}")
    print(f"CUDA:     {torch.version.cuda}")
    if not torch.cuda.is_available():
        fail("CUDA is not available. Install the NVIDIA driver and CUDA PyTorch wheel.")
    print(f"GPU:      {torch.cuda.get_device_name(0)}")
    print(f"VRAM:     {torch.cuda.get_device_properties(0).total_memory / (1024**3):.1f} GiB")

    settings = get_settings()
    info_path = settings.lerobot_root / "meta" / "info.json"
    if not info_path.exists():
        fail(f"LeRobot dataset is missing: {info_path}")

    dataset = LeRobotDataset(
        repo_id=settings.lerobot_repo_id,
        root=settings.lerobot_root,
        download_videos=False,
        video_backend="pyav",
    )
    sample = dataset[0]
    print(f"Episodes: {dataset.num_episodes}")
    print(f"Frames:   {dataset.num_frames}")
    print(f"FPS:      {dataset.fps}")
    print(f"Image:    {tuple(sample['observation.images.front'].shape)}")
    print(f"State:    {tuple(sample['observation.state'].shape)}")
    print(f"Action:   {tuple(sample['action'].shape)}")

    free_gib = shutil.disk_usage(settings.project_root).free / (1024**3)
    print(f"Disk free: {free_gib:.1f} GiB")
    if free_gib < 10:
        fail("At least 10 GiB of free disk space is recommended for checkpoints and caches.")

    print("READY: GPU, packages, video decoding, and dataset are available for ACT training.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
