from __future__ import annotations

import argparse
import time
from pathlib import Path

import _bootstrap  # noqa: F401

from src.config import PROJECT_ROOT
from src.image_io import write_image


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Find local/virtual webcam indices for OpenCV.")
    parser.add_argument("--max-index", type=int, default=10, help="Scan camera indices from 0 to this value.")
    parser.add_argument("--preview", action="store_true", help="Preview each detected camera briefly.")
    parser.add_argument("--save-snapshots", action="store_true", help="Save one snapshot per detected camera.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    try:
        import cv2  # type: ignore
    except ImportError as exc:
        raise SystemExit("opencv-python is not installed. Run `pip install -r requirements.txt`.") from exc

    snapshot_dir = PROJECT_ROOT / "logs" / "camera_index_snapshots"
    if args.save_snapshots:
        snapshot_dir.mkdir(parents=True, exist_ok=True)

    found: list[int] = []
    print("Scanning OpenCV camera indices...")
    for index in range(args.max_index + 1):
        if hasattr(cv2, "CAP_DSHOW"):
            cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        else:
            cap = cv2.VideoCapture(index)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        ok = False
        frame = None
        start = time.monotonic()
        while time.monotonic() - start < 2.0:
            ok, frame = cap.read()
            if ok and frame is not None:
                break
            time.sleep(0.05)

        if ok and frame is not None:
            height, width, channels = frame.shape
            fps = cap.get(cv2.CAP_PROP_FPS)
            print(f"FOUND index={index} shape={width}x{height} channels={channels} reported_fps={fps:.1f}")
            found.append(index)

            if args.save_snapshots:
                write_image(snapshot_dir / f"camera_index_{index}.jpg", frame)

            if args.preview:
                cv2.imshow(f"Camera index {index}", frame)
                cv2.waitKey(800)
                cv2.destroyWindow(f"Camera index {index}")
        else:
            print(f"MISS  index={index}")
        cap.release()

    if found:
        print("\nUse one of these values as --camera-source:")
        for index in found:
            print(f"  python scripts/record_dataset.py --port COM13 --camera-source {index} --disable-lerobot")
        return 0

    print("\nNo camera index was readable.")
    print("Open the Iriun Webcam PC client, open the phone app, wait until it connects, then run this again.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
