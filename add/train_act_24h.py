from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


ADD_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ADD_ROOT.parent
DATASET_ROOT = PROJECT_ROOT / "data" / "pick_place_dataset" / "lerobot"
OUTPUT_ROOT = PROJECT_ROOT / "models" / "act_pick_place_24h"
PLAN_PATH = OUTPUT_ROOT / "training_24h_plan.json"
LOG_ROOT = PROJECT_ROOT / "logs" / "training_24h"
CALIBRATION_STEPS = 2_000
BATCH_CANDIDATES = (12, 10, 8)
MIN_FREE_GIB = 25.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Calibrate and train ACT for about 24 GPU-hours.")
    parser.add_argument("--hours", type=float, default=24.0)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


def latest_checkpoint() -> tuple[int, Path] | None:
    checkpoints_root = OUTPUT_ROOT / "checkpoints"
    candidates: list[tuple[int, Path]] = []
    if checkpoints_root.is_dir():
        for path in checkpoints_root.iterdir():
            if path.is_dir() and path.name.isdigit():
                config_path = path / "pretrained_model" / "train_config.json"
                state_path = path / "training_state" / "training_step.json"
                if config_path.is_file() and state_path.is_file():
                    state = json.loads(state_path.read_text(encoding="utf-8"))
                    candidates.append((int(state["step"]), path))
    return max(candidates, default=None, key=lambda item: item[0])


def archive_failed_output(batch_size: int) -> None:
    if not OUTPUT_ROOT.exists():
        return
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = OUTPUT_ROOT.with_name(f"{OUTPUT_ROOT.name}_failed_b{batch_size}_{stamp}")
    shutil.move(str(OUTPUT_ROOT), str(target))
    print(f"Preserved failed attempt at: {target}")


def run_logged(command: list[str], label: str) -> tuple[int, float, Path]:
    LOG_ROOT.mkdir(parents=True, exist_ok=True)
    log_path = LOG_ROOT / f"{datetime.now():%Y%m%d_%H%M%S}_{label}.log"
    print("COMMAND:")
    print(" ".join(f'"{part}"' if " " in part else part for part in command))
    print(f"LOG: {log_path}")
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    started = time.monotonic()
    with log_path.open("w", encoding="utf-8") as log_file:
        process = subprocess.Popen(
            command,
            cwd=PROJECT_ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        assert process.stdout is not None
        try:
            for line in process.stdout:
                print(line, end="")
                log_file.write(line)
                log_file.flush()
        except KeyboardInterrupt:
            process.terminate()
            process.wait(timeout=30)
            raise
        return_code = process.wait()
    return return_code, time.monotonic() - started, log_path


def initial_command(batch_size: int) -> list[str]:
    return [
        sys.executable,
        "-m",
        "lerobot.scripts.lerobot_train",
        "--dataset.repo_id=local/pick_place_dataset",
        f"--dataset.root={DATASET_ROOT}",
        "--policy.type=act",
        "--policy.device=cuda",
        "--policy.use_amp=true",
        f"--output_dir={OUTPUT_ROOT}",
        "--job_name=act_pick_place_24h",
        f"--batch_size={batch_size}",
        f"--steps={CALIBRATION_STEPS}",
        f"--save_freq={CALIBRATION_STEPS}",
        "--log_freq=100",
        "--num_workers=4",
        "--wandb.enable=false",
        "--policy.repo_id=local/act_pick_place_24h",
        "--policy.push_to_hub=false",
    ]


def resume_command(checkpoint: Path, target_steps: int, save_freq: int) -> list[str]:
    config_path = checkpoint / "pretrained_model" / "train_config.json"
    return [
        sys.executable,
        "-m",
        "lerobot.scripts.lerobot_train",
        f"--config_path={config_path}",
        "--resume=true",
        f"--output_dir={OUTPUT_ROOT}",
        f"--steps={target_steps}",
        f"--save_freq={save_freq}",
        "--wandb.enable=false",
    ]


def load_dataset_info() -> tuple[int, int, float]:
    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    dataset = LeRobotDataset(
        repo_id="local/pick_place_dataset",
        root=DATASET_ROOT,
        download_videos=False,
        video_backend="pyav",
    )
    return dataset.num_episodes, dataset.num_frames, float(dataset.fps)


def write_plan(plan: dict) -> None:
    PLAN_PATH.write_text(json.dumps(plan, indent=2), encoding="utf-8")


def main() -> int:
    args = parse_args()
    if args.hours <= 0:
        fail("--hours must be greater than zero.")

    try:
        import torch
    except ImportError:
        fail("PyTorch is missing. Run add\\01_SETUP_GPU_PC.cmd first.")

    if not args.dry_run and not torch.cuda.is_available():
        fail("CUDA is unavailable. Run add\\02_CHECK_GPU_PC.cmd first.")

    episodes, frames, fps = load_dataset_info()
    if frames <= 0:
        fail("The LeRobot dataset has no frames.")
    free_gib = shutil.disk_usage(PROJECT_ROOT).free / (1024**3)
    if free_gib < MIN_FREE_GIB:
        fail(f"At least {MIN_FREE_GIB:.0f} GiB free disk space is required; found {free_gib:.1f} GiB.")

    print("=== ACT 24-HOUR TRAINING ===")
    print(f"Dataset: episodes={episodes}, frames={frames}, fps={fps:g}")
    print(f"Disk free: {free_gib:.1f} GiB")
    if torch.cuda.is_available():
        print(f"GPU: {torch.cuda.get_device_name(0)}")

    if args.dry_run:
        print("DRY RUN: calibration would try batch sizes 12, 10, then 8.")
        print(f"DRY RUN: output={OUTPUT_ROOT}")
        return 0

    if PLAN_PATH.exists():
        plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
        if plan["dataset_frames"] != frames or plan["dataset_episodes"] != episodes:
            fail("The dataset changed after this 24-hour run started. Restore that dataset or use a new output name.")
        checkpoint = latest_checkpoint()
        if checkpoint is None:
            fail(f"Training plan exists but no valid checkpoint was found in {OUTPUT_ROOT}.")
        current_step, checkpoint_path = checkpoint
        target_steps = int(plan["target_steps"])
        save_freq = int(plan["save_freq"])
        print(f"RESUME: step {current_step:,} -> {target_steps:,}")
        print(f"Planned effective epochs: {plan['effective_epochs']:.1f}")
        if current_step >= target_steps:
            print("TRAINING COMPLETE: the planned target checkpoint already exists.")
            return 0
        return_code, _, _ = run_logged(
            resume_command(checkpoint_path, target_steps, save_freq),
            f"resume_from_{current_step:06d}",
        )
        if return_code != 0:
            fail("Training stopped before completion. Run the same button again to resume from the latest checkpoint.")
        print("TRAINING COMPLETE")
        return 0

    if OUTPUT_ROOT.exists():
        fail(
            f"{OUTPUT_ROOT} already exists without a training plan. "
            "Rename that folder before starting this automated run."
        )

    selected_batch = None
    calibration_elapsed = 0.0
    for batch_size in BATCH_CANDIDATES:
        return_code, elapsed, log_path = run_logged(initial_command(batch_size), f"calibration_b{batch_size}")
        if return_code == 0:
            selected_batch = batch_size
            calibration_elapsed = elapsed
            break
        log_text = log_path.read_text(encoding="utf-8", errors="replace").lower()
        if "out of memory" not in log_text:
            fail(f"Calibration failed for a reason other than GPU memory. Read {log_path}.")
        print(f"CUDA memory was insufficient at batch {batch_size}; retrying with a smaller batch.")
        archive_failed_output(batch_size)

    if selected_batch is None:
        fail("Calibration failed even at batch size 8.")

    checkpoint = latest_checkpoint()
    if checkpoint is None:
        fail("Calibration finished but its checkpoint is missing.")
    calibration_step, checkpoint_path = checkpoint
    if calibration_step != CALIBRATION_STEPS:
        fail(f"Expected calibration step {CALIBRATION_STEPS}, found {calibration_step}.")

    target_seconds = args.hours * 3600
    steps_per_second = CALIBRATION_STEPS / max(calibration_elapsed, 1.0)
    remaining_seconds = max(0.0, target_seconds - calibration_elapsed)
    raw_target = CALIBRATION_STEPS + int(steps_per_second * remaining_seconds)
    target_steps = max(CALIBRATION_STEPS, (raw_target // 1_000) * 1_000)
    target_steps = min(target_steps, 1_000_000)
    checkpoint_steps = max(5_000, int((steps_per_second * 2 * 3600) // 1_000) * 1_000)
    save_freq = min(checkpoint_steps, 100_000)
    effective_epochs = target_steps * selected_batch / frames
    estimated_hours = target_steps / steps_per_second / 3600

    plan = {
        "requested_hours": args.hours,
        "estimated_hours": estimated_hours,
        "calibration_steps": CALIBRATION_STEPS,
        "calibration_seconds": calibration_elapsed,
        "steps_per_second": steps_per_second,
        "batch_size": selected_batch,
        "target_steps": target_steps,
        "save_freq": save_freq,
        "dataset_episodes": episodes,
        "dataset_frames": frames,
        "effective_epochs": effective_epochs,
        "output_root": str(OUTPUT_ROOT),
    }
    write_plan(plan)

    print("=== CALIBRATION RESULT ===")
    print(f"Batch size: {selected_batch}")
    print(f"Speed: {steps_per_second:.3f} steps/s")
    print(f"Target steps: {target_steps:,}")
    print(f"Effective epochs: {effective_epochs:.1f}")
    print(f"Checkpoint interval: every {save_freq:,} steps (about 2 hours)")
    print(f"Estimated active training time: {estimated_hours:.1f} hours")

    if target_steps <= calibration_step:
        print("TRAINING COMPLETE")
        return 0

    return_code, _, _ = run_logged(
        resume_command(checkpoint_path, target_steps, save_freq),
        f"train_to_{target_steps:07d}",
    )
    if return_code != 0:
        fail("Training stopped before completion. Run the same button again to resume from the latest checkpoint.")

    final_checkpoint = latest_checkpoint()
    if final_checkpoint is None or final_checkpoint[0] < target_steps:
        fail("Training process ended but the final checkpoint is missing.")
    print(f"TRAINING COMPLETE: step={final_checkpoint[0]:,}")
    print(f"Model: {final_checkpoint[1] / 'pretrained_model'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
