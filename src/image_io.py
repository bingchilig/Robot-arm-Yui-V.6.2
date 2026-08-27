from __future__ import annotations

from pathlib import Path

import numpy as np


def write_image(path: Path, image: np.ndarray) -> None:
    """Write an OpenCV image safely when the Windows path contains Unicode."""
    try:
        import cv2  # type: ignore
    except ImportError as exc:
        raise RuntimeError("opencv-python is required to save images.") from exc

    extension = path.suffix or ".jpg"
    ok, encoded = cv2.imencode(extension, image)
    if not ok:
        raise RuntimeError(f"OpenCV failed to encode image as {extension}: {path}")

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.write_bytes(encoded.tobytes())
    except OSError as exc:
        raise RuntimeError(f"Failed to write image: {path}: {exc}") from exc


def read_image(path: Path):
    """Read an OpenCV image safely when the Windows path contains Unicode."""
    try:
        import cv2  # type: ignore
    except ImportError as exc:
        raise RuntimeError("opencv-python is required to read images.") from exc

    try:
        encoded = np.frombuffer(path.read_bytes(), dtype=np.uint8)
    except OSError:
        return None
    if encoded.size == 0:
        return None
    return cv2.imdecode(encoded, cv2.IMREAD_COLOR)
