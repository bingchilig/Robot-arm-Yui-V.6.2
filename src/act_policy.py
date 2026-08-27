from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import Settings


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
        self.device = settings.device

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
