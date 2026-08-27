from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path


ADD_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ADD_ROOT.parent
DATASET_ROOT = PROJECT_ROOT / "data" / "pick_place_dataset"
EPISODES_ROOT = DATASET_ROOT / "episodes"
METADATA_ROOT = DATASET_ROOT / "metadata"
INDEX_PATH = METADATA_ROOT / "dataset_index.json"
LEROBOT_ROOT = DATASET_ROOT / "lerobot"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Recover raw-to-LeRobot READY status without duplicates.")
    parser.add_argument("--exclude", type=int, action="append", default=[])
    parser.add_argument("--min-duration", type=float, default=5.0)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def raw_episode_index(path: Path) -> int:
    return int(path.name.rsplit("_", 1)[1])


def reset_raw_statuses() -> None:
    dataset_index = read_json(INDEX_PATH)
    records = dataset_index.get("episodes", [])
    for record in records:
        record["lerobot_status"] = "DISABLED"
        index = int(record["episode_index"])
        metadata_path = METADATA_ROOT / f"episode_{index:06d}.json"
        if metadata_path.exists():
            metadata = read_json(metadata_path)
            metadata["lerobot_status"] = "DISABLED"
            metadata_path.write_text(
                json.dumps(metadata, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
    temporary_path = INDEX_PATH.with_suffix(".json.tmp")
    temporary_path.write_text(
        json.dumps(dataset_index, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary_path.replace(INDEX_PATH)


def raw_statuses_claim_existing_exports() -> bool:
    if not INDEX_PATH.exists():
        return False
    dataset_index = read_json(INDEX_PATH)
    return any(
        str(record.get("lerobot_status", "")).startswith("READY")
        for record in dataset_index.get("episodes", [])
    )


def archive_incomplete_lerobot(reason: str, dry_run: bool) -> None:
    print(f"INCOMPLETE LEROBOT DATASET: {reason}")
    if dry_run:
        print("DRY RUN: the incomplete folder would be archived and raw statuses reset.")
        return
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = LEROBOT_ROOT.with_name(f"lerobot_incomplete_{stamp}")
    suffix = 1
    while target.exists():
        target = LEROBOT_ROOT.with_name(f"lerobot_incomplete_{stamp}_{suffix}")
        suffix += 1
    shutil.move(str(LEROBOT_ROOT), str(target))
    reset_raw_statuses()
    print(f"ARCHIVED: {target}")
    print("RESET PASS: raw episodes will be exported into a clean LeRobot dataset.")


def main() -> int:
    args = parse_args()
    info_path = LEROBOT_ROOT / "meta" / "info.json"
    episode_metadata_root = LEROBOT_ROOT / "meta" / "episodes"
    episode_parquets = list(episode_metadata_root.rglob("*.parquet")) if episode_metadata_root.exists() else []
    if LEROBOT_ROOT.exists() and (not info_path.exists() or not episode_parquets):
        if not INDEX_PATH.exists():
            raise SystemExit(f"Missing raw dataset index: {INDEX_PATH}")
        archive_incomplete_lerobot(
            "info.json or meta/episodes parquet files are missing",
            args.dry_run,
        )
        return 0
    if not info_path.exists():
        if raw_statuses_claim_existing_exports():
            print("INCONSISTENT STATUS: raw metadata says episodes were exported, but no LeRobot dataset exists.")
            if args.dry_run:
                print("DRY RUN: raw LeRobot statuses would be reset.")
            else:
                reset_raw_statuses()
                print("RESET PASS: raw episodes will be exported into a clean LeRobot dataset.")
            return 0
        print("No existing LeRobot dataset; status reconciliation is not needed.")
        return 0
    if not INDEX_PATH.exists():
        raise SystemExit(f"Missing raw dataset index: {INDEX_PATH}")

    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    try:
        dataset = LeRobotDataset(
            repo_id="local/pick_place_dataset",
            root=LEROBOT_ROOT,
            download_videos=False,
            video_backend="pyav",
        )
    except Exception as exc:
        archive_incomplete_lerobot(
            f"local metadata could not be loaded ({type(exc).__name__}: {exc})",
            args.dry_run,
        )
        return 0
    existing_lengths = [int(value) for value in dataset.meta.episodes["length"]]
    excluded = set(args.exclude)
    raw_candidates: list[tuple[int, Path, dict]] = []
    for episode_dir in sorted(EPISODES_ROOT.glob("episode_*"), key=raw_episode_index):
        if not episode_dir.is_dir():
            continue
        index = raw_episode_index(episode_dir)
        manifest_path = episode_dir / "episode_manifest.json"
        if index in excluded or not manifest_path.exists():
            continue
        manifest = read_json(manifest_path)
        if float(manifest.get("duration_s", 0.0)) < args.min_duration:
            continue
        raw_candidates.append((index, episode_dir, manifest))

    if len(existing_lengths) > len(raw_candidates):
        raise SystemExit(
            f"Existing LeRobot episodes ({len(existing_lengths)}) exceed eligible raw episodes "
            f"({len(raw_candidates)}). Refusing to guess."
        )

    recovered_indices: list[int] = []
    for lerobot_index, existing_length in enumerate(existing_lengths):
        raw_index, episode_dir, manifest = raw_candidates[lerobot_index]
        raw_length = int(manifest.get("frames", -1))
        if raw_length != existing_length:
            raise SystemExit(
                f"Episode mapping mismatch at LeRobot episode {lerobot_index}: "
                f"{episode_dir.name} has {raw_length} frames, LeRobot has {existing_length}. "
                "Refusing to mark anything READY."
            )
        recovered_indices.append(raw_index)

    print(
        f"MATCH: {len(recovered_indices)} existing LeRobot episode(s) correspond to raw "
        f"episodes {recovered_indices[0] if recovered_indices else 'none'}.."
        f"{recovered_indices[-1] if recovered_indices else 'none'} (excluded gaps preserved)."
    )
    if args.dry_run:
        print("DRY RUN: no metadata was changed.")
        return 0

    dataset_index = read_json(INDEX_PATH)
    records = {
        int(record["episode_index"]): record
        for record in dataset_index.get("episodes", [])
    }
    for lerobot_index, raw_index in enumerate(recovered_indices):
        status = f"READY_RECOVERED: lerobot_episode={lerobot_index}"
        if raw_index not in records:
            raise SystemExit(f"Raw episode {raw_index} is missing from dataset_index.json.")
        records[raw_index]["lerobot_status"] = status
        metadata_path = METADATA_ROOT / f"episode_{raw_index:06d}.json"
        if metadata_path.exists():
            metadata = read_json(metadata_path)
            metadata["lerobot_status"] = status
            metadata_path.write_text(
                json.dumps(metadata, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

    dataset_index["episodes"] = [records[index] for index in sorted(records)]
    temporary_path = INDEX_PATH.with_suffix(".json.tmp")
    temporary_path.write_text(
        json.dumps(dataset_index, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary_path.replace(INDEX_PATH)
    print(f"STATUS RECOVERY PASS: marked {len(recovered_indices)} raw episode(s) READY.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
