from __future__ import annotations

import argparse
import time
from pathlib import Path

import cv2
import numpy as np


def make_tile(index: int, frame: np.ndarray | None, message: str) -> np.ndarray:
    if frame is None:
        tile = np.zeros((270, 360, 3), dtype=np.uint8)
        cv2.putText(tile, message, (16, 145), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (80, 80, 255), 2)
    else:
        tile = cv2.resize(frame, (360, 270), interpolation=cv2.INTER_AREA)
    cv2.rectangle(tile, (0, 0), (360, 38), (0, 0, 0), -1)
    cv2.putText(tile, f"CAMERA {index}", (12, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2)
    return tile


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture numbered previews from Windows camera indices.")
    parser.add_argument("--max-index", type=int, default=7)
    parser.add_argument("--output", type=Path, default=Path("camera_probe"))
    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    tiles: list[np.ndarray] = []
    found: list[int] = []

    for index in range(args.max_index + 1):
        capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        frame = None
        if capture.isOpened():
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline:
                ok, candidate = capture.read()
                if ok and candidate is not None:
                    frame = candidate
                    time.sleep(0.05)
            if frame is not None:
                found.append(index)
                cv2.imwrite(str(args.output / f"camera_{index}.jpg"), frame)
        capture.release()
        tiles.append(make_tile(index, frame, "NO VIDEO"))

    columns = 2
    rows = (len(tiles) + columns - 1) // columns
    blank = np.zeros_like(tiles[0])
    tiles.extend([blank] * (rows * columns - len(tiles)))
    sheet = np.vstack([np.hstack(tiles[row * columns : (row + 1) * columns]) for row in range(rows)])
    sheet_path = args.output / "camera_contact_sheet.jpg"
    cv2.imwrite(str(sheet_path), sheet)
    print(f"Found camera indices: {found}")
    print(f"Contact sheet: {sheet_path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
