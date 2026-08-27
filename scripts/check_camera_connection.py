from __future__ import annotations

import argparse
import socket
import time
from pathlib import Path
from urllib.parse import urlparse

import _bootstrap  # noqa: F401

from src.config import PROJECT_ROOT
from src.image_io import write_image


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check that a network camera is reachable and readable.")
    parser.add_argument("--source", help="Full camera URL, for example rtsp://192.168.0.10:554/stream1")
    parser.add_argument("--index", type=int, help="Local or virtual webcam index, for example 0, 1, or 2.")
    parser.add_argument("--host", help="Camera IP address or host name.")
    parser.add_argument("--port", type=int, help="Camera network port, for example 554 or 8080.")
    parser.add_argument("--scheme", default="rtsp", choices=["rtsp", "http", "https"], help="Camera URL scheme.")
    parser.add_argument("--path", default="", help="Camera stream path, for example /stream1 or /video.")
    parser.add_argument("--username", default="", help="Camera username, if required.")
    parser.add_argument("--password", default="", help="Camera password, if required.")
    parser.add_argument("--timeout", type=float, default=5.0, help="Socket/OpenCV read timeout in seconds.")
    parser.add_argument("--duration", type=float, default=5.0, help="How long to read frames.")
    parser.add_argument("--preview", action="store_true", help="Show a live preview window while checking.")
    parser.add_argument(
        "--snapshot",
        default=str(PROJECT_ROOT / "logs" / "camera_check_snapshot.jpg"),
        help="Where to save the last readable frame.",
    )
    return parser.parse_args()


def build_source(args: argparse.Namespace) -> str:
    if args.index is not None:
        return str(args.index)
    if args.source:
        return args.source
    if not args.host or args.port is None:
        raise SystemExit("Use either --source, or --host plus --port.")

    auth = ""
    if args.username:
        auth = args.username
        if args.password:
            auth += f":{args.password}"
        auth += "@"

    path = args.path
    if path and not path.startswith("/"):
        path = "/" + path
    return f"{args.scheme}://{auth}{args.host}:{args.port}{path}"


def tcp_target(source: str) -> tuple[str, int] | None:
    parsed = urlparse(source)
    if not parsed.hostname:
        return None
    if parsed.port:
        return parsed.hostname, parsed.port
    defaults = {"rtsp": 554, "http": 80, "https": 443}
    port = defaults.get(parsed.scheme)
    return None if port is None else (parsed.hostname, port)


def check_tcp(source: str, timeout: float) -> tuple[bool, str]:
    target = tcp_target(source)
    if target is None:
        return False, "SKIPPED: source has no network host/port"

    host, port = target
    start = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            elapsed_ms = (time.monotonic() - start) * 1000.0
            return True, f"CONNECTED to {host}:{port} in {elapsed_ms:.0f} ms"
    except OSError as exc:
        return False, f"FAILED to connect to {host}:{port}: {exc}"


def opencv_source(source: str) -> int | str:
    return int(source) if source.isdigit() else source


def check_video(source: str, timeout: float, duration: float, preview: bool, snapshot: Path) -> tuple[bool, dict]:
    try:
        import cv2  # type: ignore
    except ImportError as exc:
        raise SystemExit("opencv-python is not installed. Run `pip install -r requirements.txt`.") from exc

    capture_source = opencv_source(source)
    if isinstance(capture_source, int) and hasattr(cv2, "CAP_DSHOW"):
        cap = cv2.VideoCapture(capture_source, cv2.CAP_DSHOW)
    else:
        cap = cv2.VideoCapture(capture_source)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    if hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
        cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, int(timeout * 1000))
    if hasattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC"):
        cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, int(timeout * 1000))

    if not cap.isOpened():
        cap.release()
        return False, {"error": "OpenCV VideoCapture could not open this source."}

    start = time.monotonic()
    deadline = start + max(duration, 0.5)
    first_frame_time = None
    last_frame_time = None
    frame_count = 0
    frame_shape = None
    last_frame = None

    while time.monotonic() < deadline:
        ok, frame = cap.read()
        now = time.monotonic()
        if not ok or frame is None:
            if now - start > timeout and frame_count == 0:
                break
            time.sleep(0.02)
            continue

        if first_frame_time is None:
            first_frame_time = now
            frame_shape = tuple(int(v) for v in frame.shape)
        last_frame_time = now
        frame_count += 1
        last_frame = frame

        if preview:
            cv2.imshow("Camera Connection Check", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q"), ord("Q")):
                break

    cap.release()
    if preview:
        cv2.destroyAllWindows()

    if last_frame is not None:
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        write_image(snapshot, last_frame)

    elapsed = (last_frame_time or time.monotonic()) - (first_frame_time or start)
    fps = 0.0 if elapsed <= 0 else frame_count / elapsed
    return frame_count > 0, {
        "frames": frame_count,
        "fps": fps,
        "shape": frame_shape,
        "snapshot": str(snapshot) if last_frame is not None else "",
    }


def main() -> int:
    args = parse_args()
    source = build_source(args)
    snapshot = Path(args.snapshot)

    tcp_ok, tcp_message = check_tcp(source, args.timeout)
    video_ok, video_info = check_video(source, args.timeout, args.duration, args.preview, snapshot)

    print("\nCAMERA CHECK RESULT")
    print(f"Source: {source}")
    print(f"TCP: {tcp_message}")
    print(f"VideoCapture: {'CONNECTED' if video_ok else 'FAILED'}")

    if video_ok:
        print(f"Frames read: {video_info['frames']}")
        print(f"Estimated FPS: {video_info['fps']:.1f}")
        print(f"Frame shape: {video_info['shape']}")
        print(f"Snapshot: {video_info['snapshot']}")
        return 0

    print(f"Error: {video_info.get('error', 'No frame was readable.')}")
    if not tcp_ok:
        print("Hint: IP address, port number, firewall, or camera power/network may be wrong.")
    else:
        print("Hint: TCP is open, but the stream URL/path/username/password may be wrong.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
