from __future__ import annotations

import argparse
import subprocess
import sys

import _bootstrap  # noqa: F401

from src.config import get_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Train an ACT policy with LeRobot.")
    parser.add_argument("--dataset-name")
    parser.add_argument("--device", default=None)
    parser.add_argument("--batch-size", type=int, default=10)
    parser.add_argument("--steps", type=int, default=25000)
    parser.add_argument("--output-dir")
    parser.add_argument("--policy-repo-id", default="local/act_pick_place")
    parser.add_argument("--push-to-hub", action="store_true")
    parser.add_argument("--wandb", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Print the command without executing it.")
    args = parser.parse_args()

    settings = get_settings().with_overrides(dataset_name=args.dataset_name, device=args.device)
    output_dir = args.output_dir or str(settings.models_root / "act_pick_place")
    cmd = [
        sys.executable,
        "-m",
        "lerobot.scripts.lerobot_train",
        f"--dataset.repo_id={settings.lerobot_repo_id}",
        f"--dataset.root={settings.lerobot_root}",
        "--policy.type=act",
        f"--policy.device={settings.device}",
        f"--output_dir={output_dir}",
        "--job_name=act_pick_place",
        f"--batch_size={args.batch_size}",
        f"--steps={args.steps}",
        f"--wandb.enable={str(args.wandb).lower()}",
        f"--policy.repo_id={args.policy_repo_id}",
        f"--policy.push_to_hub={str(args.push_to_hub).lower()}",
    ]
    print(" ".join(cmd))
    if args.dry_run:
        return 0
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
