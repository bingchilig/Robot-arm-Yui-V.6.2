from __future__ import annotations

import argparse
import json
from pathlib import Path

import _bootstrap  # noqa: F401

from src.config import get_settings
from src.dataset_manager import DatasetManager
from src.dataset_validator import DatasetValidator


def episode_index(episode_dir: Path) -> int:
    try:
        return int(episode_dir.name.rsplit("_", 1)[1])
    except (IndexError, ValueError) as exc:
        raise RuntimeError(f"Unexpected episode directory name: {episode_dir.name}") from exc


def episode_duration(episode_dir: Path) -> float:
    manifest_path = episode_dir / "episode_manifest.json"
    if not manifest_path.exists():
        return 0.0
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return float(manifest.get("duration_s", 0.0))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export completed raw episodes to a local LeRobot dataset."
    )
    parser.add_argument("--dataset-name")
    parser.add_argument(
        "--exclude",
        type=int,
        nargs="*",
        default=[],
        metavar="EPISODE",
        help="Episode numbers to leave out, for example: --exclude 15 22",
    )
    parser.add_argument(
        "--min-duration",
        type=float,
        default=5.0,
        help="Skip episodes shorter than this many seconds (default: 5).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and list episodes without writing the LeRobot dataset.",
    )
    args = parser.parse_args()

    settings = get_settings().with_overrides(dataset_name=args.dataset_name, lerobot_enabled=True)
    manager = DatasetManager(settings)
    manager.initialize()
    validator = DatasetValidator(settings)

    excluded = set(args.exclude)
    episode_dirs = sorted(
        (path for path in manager.episodes_dir.glob("episode_*") if path.is_dir()),
        key=episode_index,
    )
    if not episode_dirs:
        raise SystemExit(f"No completed episodes were found in {manager.episodes_dir}")

    ready_indices = manager.lerobot_ready_episode_indices
    info_path = settings.lerobot_root / "meta" / "info.json"
    if ready_indices and not info_path.exists():
        raise SystemExit(
            "Metadata says some episodes were exported, but lerobot/meta/info.json is missing. "
            "Do not continue because that could duplicate episodes."
        )

    selected: list[Path] = []
    validation_failures = 0
    print("Checking completed raw episodes...")
    for episode_dir in episode_dirs:
        index = episode_index(episode_dir)
        duration = episode_duration(episode_dir)
        if index in excluded:
            print(f"SKIP {episode_dir.name}: explicitly excluded")
            continue
        if duration < args.min_duration:
            print(
                f"SKIP {episode_dir.name}: duration {duration:.1f}s is below "
                f"{args.min_duration:.1f}s"
            )
            continue
        if index in ready_indices:
            print(f"SKIP {episode_dir.name}: already exported")
            continue

        result = validator.validate(episode_dir)
        if not result.valid:
            validation_failures += 1
            print(f"FAIL {episode_dir.name}")
            for error in result.errors:
                print(f"  {error}")
            continue
        selected.append(episode_dir)
        print(
            f"OK   {episode_dir.name}: frames={result.stats.get('frames', 0)} "
            f"duration={duration:.1f}s fps={result.stats.get('fps', 0.0):.2f}"
        )

    if validation_failures:
        raise SystemExit(
            f"Stopped because {validation_failures} episode(s) failed validation. "
            "Exclude or repair them, then run the export again."
        )
    if args.dry_run:
        print(f"Dry run complete: {len(selected)} episode(s) would be exported.")
        return 0
    if not selected:
        print("Nothing to export.")
        return 0

    print(f"Exporting {len(selected)} episode(s) to {settings.lerobot_root}...")
    exported = 0
    for position, episode_dir in enumerate(selected, start=1):
        index = episode_index(episode_dir)
        print(f"[{position}/{len(selected)}] {episode_dir.name}")
        status = manager.append_to_lerobot(episode_dir)
        manager.set_lerobot_status(index, status)
        if not status.startswith("READY"):
            raise SystemExit(
                f"LeRobot export failed at {episode_dir.name}: {status}\n"
                f"Details are in {manager.logs_dir}."
            )
        exported += 1

    print(f"LeRobot export complete: {exported} episode(s)")
    print(f"Dataset root: {settings.lerobot_root}")
    print("Next: python scripts/train_act.py --device cuda --batch-size 10 --steps 25000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
