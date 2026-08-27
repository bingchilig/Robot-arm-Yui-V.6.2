from __future__ import annotations

import argparse
import math
import time
from pathlib import Path


ADD_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ADD_ROOT.parent
DATASET_ROOT = PROJECT_ROOT / "data" / "pick_place_dataset" / "lerobot"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test a trained ACT checkpoint without a robot.")
    parser.add_argument("--model-root", default="models/act_pick_place")
    return parser.parse_args()


def find_policy_path(model_root: Path) -> Path:
    checkpoints_root = model_root / "checkpoints"
    last = checkpoints_root / "last" / "pretrained_model"
    if last.is_dir():
        return last

    candidates = [
        path
        for path in checkpoints_root.glob("*/pretrained_model")
        if path.is_dir() and path.parent.name.isdigit()
    ]
    if not candidates:
        raise SystemExit(
            f"No trained model was found in {checkpoints_root}. Finish training before this test."
        )
    return max(candidates, key=lambda path: int(path.parent.name))


def main() -> int:
    import torch
    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    from lerobot.policies.act.modeling_act import ACTPolicy
    from lerobot.policies.factory import make_pre_post_processors

    if not torch.cuda.is_available():
        raise SystemExit("CUDA is unavailable. Run 02_CHECK_GPU_PC.cmd first.")

    args = parse_args()
    model_root = Path(args.model_root).expanduser()
    if not model_root.is_absolute():
        model_root = PROJECT_ROOT / model_root
    policy_path = find_policy_path(model_root)
    print(f"Policy: {policy_path}")
    dataset = LeRobotDataset(
        repo_id="local/pick_place_dataset",
        root=DATASET_ROOT,
        download_videos=False,
        video_backend="pyav",
    )
    policy = ACTPolicy.from_pretrained(policy_path, local_files_only=True)
    policy.eval()
    policy.to("cuda")
    preprocessor, postprocessor = make_pre_post_processors(
        policy_cfg=policy.config,
        pretrained_path=str(policy_path),
        preprocessor_overrides={"device_processor": {"device": "cuda"}},
    )

    sample_indices = sorted({0, len(dataset) // 4, len(dataset) // 2, (len(dataset) * 3) // 4, len(dataset) - 1})
    for sample_index in sample_indices:
        sample = dataset[sample_index]
        observation = {
            "observation.images.front": sample["observation.images.front"].unsqueeze(0),
            "observation.state": sample["observation.state"].unsqueeze(0),
        }
        policy.reset()
        torch.cuda.synchronize()
        started = time.perf_counter()
        with torch.inference_mode():
            processed = preprocessor(observation)
            prediction = postprocessor(policy.select_action(processed))
        torch.cuda.synchronize()
        latency_ms = (time.perf_counter() - started) * 1000

        predicted = prediction.detach().cpu().reshape(-1).tolist()[:6]
        recorded = sample["action"].detach().cpu().reshape(-1).tolist()[:6]
        if len(predicted) != 6 or any(not math.isfinite(value) for value in predicted):
            raise SystemExit(f"Invalid prediction at frame {sample_index}: {predicted}")
        print(
            f"frame={sample_index:05d} "
            f"recorded={[round(value, 1) for value in recorded]} "
            f"predicted={[round(value, 1) for value in predicted]} "
            f"latency={latency_ms:.1f}ms"
        )

    print("PASS: The checkpoint, processors, dataset video, and CUDA inference all work without a robot.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
