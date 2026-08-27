from __future__ import annotations

import argparse

import _bootstrap  # noqa: F401

from src.config import get_settings
from src.dataset_manager import DatasetManager
from src.dataset_validator import DatasetValidator


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate completed raw episodes.")
    parser.add_argument("--dataset-name")
    args = parser.parse_args()
    settings = get_settings().with_overrides(dataset_name=args.dataset_name)
    manager = DatasetManager(settings)
    manager.initialize()
    validator = DatasetValidator(settings)

    failures = 0
    for episode_dir in sorted(manager.episodes_dir.glob("episode_*")):
        if not episode_dir.is_dir():
            continue
        result = validator.validate(episode_dir)
        status = "OK" if result.valid else "FAIL"
        print(f"{status} {episode_dir.name}: frames={result.stats.get('frames')} fps={result.stats.get('fps', 0):.2f}")
        for error in result.errors:
            print(f"  ERROR: {error}")
        for warning in result.warnings:
            print(f"  WARN: {warning}")
        failures += 0 if result.valid else 1

    summary = manager.summary()
    print(f"Total successful episodes: {summary['total_successful_episodes']}")
    print(f"Total rejected episodes: {summary['total_rejected_episodes']}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

