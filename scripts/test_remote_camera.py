from __future__ import annotations

import argparse

import _bootstrap  # noqa: F401

from src.config import get_settings
from src.remote_camera import create_camera


def main() -> int:
    import cv2  # type: ignore

    parser = argparse.ArgumentParser(description="Preview the configured remote camera.")
    parser.add_argument(
        "--camera-source",
        default="1",
        help="Camera URL or OpenCV camera index. Defaults to Iriun index 1.",
    )
    parser.add_argument("--mock-camera", action="store_true")
    args = parser.parse_args()

    settings = get_settings().with_overrides(
        camera_source=args.camera_source,
        mock_camera=True if args.mock_camera else None,
    )
    camera = create_camera(settings)
    camera.connect()
    try:
        while True:
            frame = camera.read()
            if frame is not None:
                cv2.imshow("Remote Camera Test", frame.image)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q"), ord("Q")):
                break
    finally:
        camera.release()
        cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
