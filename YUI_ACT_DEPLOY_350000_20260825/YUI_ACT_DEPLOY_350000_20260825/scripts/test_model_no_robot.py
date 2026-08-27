from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np


DEPLOY_ROOT = Path(__file__).resolve().parents[1]
if str(DEPLOY_ROOT) not in sys.path:
    sys.path.insert(0, str(DEPLOY_ROOT))

from src.act_policy import ACTPolicyRunner
from src.config import get_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Load and test the packaged ACT model without hardware.")
    parser.add_argument("--device", default="auto", choices=("auto", "cuda", "xpu", "cpu"))
    args = parser.parse_args()

    import torch

    model_path = DEPLOY_ROOT / "model"
    settings = get_settings().with_overrides(policy_path=str(model_path), device=args.device)
    runner = ACTPolicyRunner(settings)
    device = runner.device
    runner.load()

    image = np.zeros((480, 640, 3), dtype=np.uint8)
    image[170:310, 260:390] = (40, 180, 240)
    state = list(settings.home_pose)
    latencies: list[float] = []
    action: list[float] = []
    for _ in range(4):
        runner.reset()
        if device == "cuda":
            torch.cuda.synchronize()
        elif device == "xpu":
            torch.xpu.synchronize()
        started = time.perf_counter()
        prediction = runner.select_action(image, state)
        if device == "cuda":
            torch.cuda.synchronize()
        elif device == "xpu":
            torch.xpu.synchronize()
        latencies.append((time.perf_counter() - started) * 1000)
        action = prediction.action

    if len(action) != 6 or any(not math.isfinite(value) for value in action):
        raise SystemExit(f"FAIL: Invalid six-joint prediction: {action}")

    warm_latency = sum(latencies[1:]) / max(1, len(latencies) - 1)
    print(f"Model: {model_path}")
    print(f"Device: {device}")
    print(f"Output: {[round(value, 2) for value in action]}")
    print(f"Warm latency: {warm_latency:.1f} ms")
    print("PASS: Model and processors work. No camera, serial port, Arduino, or robot was accessed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
