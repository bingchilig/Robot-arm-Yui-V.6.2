from __future__ import annotations

import shutil
import sys
from pathlib import Path


ADD_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ADD_ROOT.parent
DATASET_ROOT = PROJECT_ROOT / "data" / "pick_place_dataset" / "lerobot"


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


def main() -> int:
    if sys.version_info[:2] != (3, 11):
        fail(f"Python 3.11 is required. Current: {sys.version.split()[0]}")

    try:
        import torch
    except ImportError:
        fail("PyTorch is not installed. Run 01_SETUP_GPU_PC.cmd.")

    try:
        import lerobot
        from lerobot.datasets.lerobot_dataset import LeRobotDataset
    except ImportError:
        fail("LeRobot is not installed. Run 01_SETUP_GPU_PC.cmd.")

    print(f"Python:   {sys.version.split()[0]}")
    print(f"PyTorch:  {torch.__version__}")
    print(f"LeRobot:  {getattr(lerobot, '__version__', 'unknown')}")
    print(f"CUDA:     {torch.version.cuda}")
    if not torch.cuda.is_available():
        fail("CUDA is not available. Check the NVIDIA driver and CUDA PyTorch installation.")
    print(f"GPU:      {torch.cuda.get_device_name(0)}")
    print(f"VRAM:     {torch.cuda.get_device_properties(0).total_memory / (1024**3):.1f} GiB")

    info_path = DATASET_ROOT / "meta" / "info.json"
    if not info_path.exists():
        fail(f"LeRobot dataset is missing: {info_path}")

    dataset = LeRobotDataset(
        repo_id="local/pick_place_dataset",
        root=DATASET_ROOT,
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

    free_gib = shutil.disk_usage(PROJECT_ROOT).free / (1024**3)
    print(f"Disk free: {free_gib:.1f} GiB")
    if free_gib < 25:
        fail("At least 25 GiB of free disk space is required for the 24-hour run.")

    print("READY: GPU, packages, video decoding, and dataset are ready for ACT training.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
