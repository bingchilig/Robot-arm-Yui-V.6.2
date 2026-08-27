from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EpisodePaths:
    episode_index: int
    tmp_dir: Path
    images_dir: Path
    steps_path: Path
    manifest_path: Path


@dataclass
class ValidationResult:
    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)


@dataclass
class CommitResult:
    episode_index: int
    episode_dir: Path
    metadata_path: Path
    lerobot_status: str
    validation: ValidationResult

