from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import Settings


def resolve_torch_device(requested: str) -> str:
    """Resolve a requested inference device and fail with an actionable message."""
    try:
        import torch  # type: ignore
    except ImportError as exc:
        raise RuntimeError("PyTorch is required for ACT inference.") from exc

    device = requested.strip().lower()
    if device == "auto":
        if torch.cuda.is_available():
            return "cuda"
        if hasattr(torch, "xpu") and torch.xpu.is_available():
            return "xpu"
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
        return "cpu"
    if device.startswith("cuda"):
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA was requested, but no usable NVIDIA CUDA device was found.")
        return device
    if device == "xpu":
        if not hasattr(torch, "xpu") or not torch.xpu.is_available():
            raise RuntimeError(
                "Intel XPU was requested, but it is unavailable. "
                "Install the Intel GPU driver and the PyTorch XPU wheel."
            )
        return device
    if device == "mps":
        if not hasattr(torch.backends, "mps") or not torch.backends.mps.is_available():
            raise RuntimeError("MPS was requested, but it is unavailable.")
        return device
    if device == "cpu":
        return device
    raise RuntimeError(f"Unsupported inference device: {requested}. Use auto, cuda, xpu, mps, or cpu.")


@dataclass
class PolicyOutput:
    action: list[float]
    latency_s: float
    source: str


class ACTPolicyRunner:
    def __init__(self, settings: Settings, dry_run_without_policy: bool = False) -> None:
        self.settings = settings
        self.dry_run_without_policy = dry_run_without_policy
        self.policy = None
        self.preprocessor = None
        self.postprocessor = None
        self.device = resolve_torch_device(settings.device)

    def load(self) -> None:
        if not self.settings.policy_path:
            if self.dry_run_without_policy:
                return
            raise RuntimeError("No policy path configured. Pass --policy-path or set ROBOT_POLICY_PATH.")

        try:
            import torch  # type: ignore
            from lerobot.policies.factory import make_pre_post_processors  # type: ignore
            from lerobot.policies.act.modeling_act import ACTPolicy  # type: ignore
        except ImportError as exc:
            raise RuntimeError("LeRobot and torch are required for ACT inference.") from exc

        self._torch = torch
        policy_path = self._resolve_policy_path()
        self.policy = ACTPolicy.from_pretrained(str(policy_path), local_files_only=True)
        self.policy.eval()
        self.policy.to(self.device)
        self.policy.config.device = self.device
        self.preprocessor, self.postprocessor = make_pre_post_processors(
            policy_cfg=self.policy.config,
            pretrained_path=str(policy_path),
            preprocessor_overrides={"device_processor": {"device": self.device}},
        )
        if hasattr(self.policy, "reset"):
            self.policy.reset()

    def reset(self) -> None:
        if self.policy is not None and hasattr(self.policy, "reset"):
            self.policy.reset()

    def _resolve_policy_path(self) -> Path:
        requested = Path(self.settings.policy_path).expanduser()
        if requested.is_dir():
            return requested.resolve()

        checkpoints_root = None
        if requested.name == "pretrained_model" and requested.parent.name == "last":
            checkpoints_root = requested.parent.parent

        if checkpoints_root is not None and checkpoints_root.is_dir():
            candidates = [
                path
                for path in checkpoints_root.glob("*/pretrained_model")
                if path.is_dir() and path.parent.name.isdigit()
            ]
            if candidates:
                selected = max(candidates, key=lambda path: int(path.parent.name))
                print(f"Policy path '{requested}' was not found; using latest checkpoint: {selected}")
                return selected.resolve()

        raise RuntimeError(
            f"Model checkpoint folder not found: {requested.resolve()}. "
            "Copy the trained models folder or pass an existing pretrained_model directory."
        )

    def select_action(self, image_bgr: np.ndarray, state: list[float]) -> PolicyOutput:
        start = time.monotonic()
        if self.policy is None:
            return PolicyOutput(action=list(state), latency_s=time.monotonic() - start, source="dry_run_identity")

        torch = self._torch
        image_feature = self.policy.config.input_features.get("observation.images.front")
        if image_feature is None or len(image_feature.shape) != 3:
            raise RuntimeError("The ACT checkpoint has no valid observation.images.front feature.")
        expected_height, expected_width = image_feature.shape[-2:]
        if image_bgr.shape[:2] != (expected_height, expected_width):
            import cv2  # type: ignore

            image_bgr = cv2.resize(image_bgr, (expected_width, expected_height), interpolation=cv2.INTER_AREA)
        rgb = image_bgr[:, :, ::-1].copy()
        image = torch.from_numpy(rgb).to(self.device)
        if image.ndim == 3:
            image = image.permute(2, 0, 1).float() / 255.0
            image = image.unsqueeze(0)
        state_tensor = torch.tensor(state, dtype=torch.float32, device=self.device).unsqueeze(0)

        observation = {
            "observation.images.front": image,
            "observation.state": state_tensor,
        }
        if self.preprocessor is None or self.postprocessor is None:
            raise RuntimeError("ACT policy processors are not loaded.")
        with torch.no_grad():
            observation = self.preprocessor(observation)
            output = self.policy.select_action(observation)
            output = self.postprocessor(output)

        if hasattr(output, "detach"):
            output = output.detach().cpu().numpy()
        action_array = np.asarray(output, dtype=np.float32)
        action = action_array.reshape(-1)[:6].astype(float).tolist()
        return PolicyOutput(action=action, latency_s=time.monotonic() - start, source="act")
