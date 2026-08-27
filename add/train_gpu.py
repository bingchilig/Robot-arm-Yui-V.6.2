from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


ADD_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ADD_ROOT.parent
DATASET_ROOT = PROJECT_ROOT / "data" / "pick_place_dataset" / "lerobot"
OUTPUT_ROOT = PROJECT_ROOT / "models" / "act_pick_place"


def main() -> int:
    parser = argparse.ArgumentParser(description="Train the YUI ACT policy on an NVIDIA GPU.")
    parser.add_argument("--batch-size", type=int, default=10)
    parser.add_argument("--steps", type=int, default=25000)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    info_path = DATASET_ROOT / "meta" / "info.json"
    if not info_path.exists():
        raise SystemExit(f"LeRobot dataset is missing: {info_path}")

    try:
        import torch
    except ImportError as exc:
        raise SystemExit("PyTorch is missing. Run 01_SETUP_GPU_PC.cmd first.") from exc
    if not torch.cuda.is_available():
        raise SystemExit("CUDA is unavailable. Run 02_CHECK_GPU_PC.cmd and fix the reported error.")

    cmd = [
        sys.executable,
        "-m",
        "lerobot.scripts.lerobot_train",
        "--dataset.repo_id=local/pick_place_dataset",
        f"--dataset.root={DATASET_ROOT}",
        "--policy.type=act",
        "--policy.device=cuda",
        f"--output_dir={OUTPUT_ROOT}",
        "--job_name=act_pick_place",
        f"--batch_size={args.batch_size}",
        f"--steps={args.steps}",
        "--wandb.enable=false",
        "--policy.repo_id=local/act_pick_place",
        "--policy.push_to_hub=false",
    ]
    print(" ".join(str(part) for part in cmd))
    if args.dry_run:
        return 0
    return subprocess.call(cmd, cwd=PROJECT_ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
