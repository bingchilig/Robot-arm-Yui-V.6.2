from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any

import numpy as np

from .config import Settings


@dataclass
class CameraFrame:
    image: np.ndarray
    timestamp_monotonic: float
    sequence: int


class RemoteCamera:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.source = settings.camera_source
        self._capture: Any = None
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._running = threading.Event()
        self._latest: CameraFrame | None = None
        self._connected = False
        self._sequence = 0
        self._fps_window: list[float] = []
        self._last_reconnect_attempt = 0.0

    def connect(self) -> None:
        if not self.source:
            raise RuntimeError(
                "CAMERA_SOURCE is empty. Pass a webcam index such as --camera-source 1 "
                "or an RTSP/HTTP/MJPEG camera URL."
            )
        self._open_capture()
        self._running.set()
        self._thread = threading.Thread(target=self._capture_loop, name="remote-camera", daemon=True)
        self._thread.start()

    def read(self) -> CameraFrame | None:
        with self._lock:
            if self._latest is None:
                return None
            return CameraFrame(self._latest.image.copy(), self._latest.timestamp_monotonic, self._latest.sequence)

    def reconnect(self) -> None:
        self._close_capture()
        self._open_capture()

    def release(self) -> None:
        self._running.clear()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._close_capture()

    def is_connected(self) -> bool:
        return self._connected

    @property
    def frame_age_s(self) -> float | None:
        with self._lock:
            if self._latest is None:
                return None
            return time.monotonic() - self._latest.timestamp_monotonic

    @property
    def fps(self) -> float:
        with self._lock:
            stamps = list(self._fps_window)
        if len(stamps) < 2:
            return 0.0
        duration = stamps[-1] - stamps[0]
        return 0.0 if duration <= 0 else (len(stamps) - 1) / duration

    def _open_capture(self) -> None:
        try:
            import cv2  # type: ignore
        except ImportError as exc:
            raise RuntimeError("opencv-python is required. Install it with `pip install opencv-python`.") from exc

        source: int | str = self.source
        if isinstance(source, str) and source.isdigit():
            source = int(source)
        if isinstance(source, int) and hasattr(cv2, "CAP_DSHOW"):
            cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)
        else:
            cap = cv2.VideoCapture(source)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if self.settings.camera_width:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.settings.camera_width)
        if self.settings.camera_height:
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.settings.camera_height)
        self._capture = cap
        self._connected = bool(cap.isOpened())
        self._last_reconnect_attempt = time.monotonic()

    def _close_capture(self) -> None:
        cap = self._capture
        self._capture = None
        self._connected = False
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass

    def _capture_loop(self) -> None:
        while self._running.is_set():
            cap = self._capture
            if cap is None or not cap.isOpened():
                self._connected = False
                self._maybe_reconnect()
                time.sleep(0.05)
                continue

            ok, image = cap.read()
            now = time.monotonic()
            if not ok or image is None:
                self._connected = False
                self._maybe_reconnect()
                time.sleep(0.02)
                continue

            self._connected = True
            with self._lock:
                self._sequence += 1
                self._latest = CameraFrame(image=image, timestamp_monotonic=now, sequence=self._sequence)
                self._fps_window.append(now)
                self._fps_window = self._fps_window[-120:]

    def _maybe_reconnect(self) -> None:
        now = time.monotonic()
        if now - self._last_reconnect_attempt < self.settings.camera_reconnect_interval_s:
            return
        self._last_reconnect_attempt = now
        try:
            self.reconnect()
        except Exception:
            self._connected = False


class MockCamera(RemoteCamera):
    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.source = "mock"

    def connect(self) -> None:
        self._running.set()
        self._connected = True
        self._thread = threading.Thread(target=self._mock_loop, name="mock-camera", daemon=True)
        self._thread.start()

    def reconnect(self) -> None:
        self._connected = True

    def release(self) -> None:
        self._running.clear()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

    def _mock_loop(self) -> None:
        try:
            import cv2  # type: ignore
        except ImportError:
            cv2 = None

        while self._running.is_set():
            now = time.monotonic()
            image = np.zeros((480, 640, 3), dtype=np.uint8)
            phase = int((now * 80) % 540)
            image[:, :, 1] = 32
            image[:, :, 2] = 64
            x0 = 50 + phase
            x1 = min(x0 + 70, image.shape[1] - 1)
            if x0 < image.shape[1]:
                image[180:300, x0:x1, :] = (40, 180, 240)
            if cv2 is not None:
                cv2.putText(image, "MOCK CAMERA", (24, 44), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
            with self._lock:
                self._sequence += 1
                self._latest = CameraFrame(image=image, timestamp_monotonic=now, sequence=self._sequence)
                self._fps_window.append(now)
                self._fps_window = self._fps_window[-120:]
            time.sleep(1.0 / max(self.settings.recording_hz, 1))


def create_camera(settings: Settings) -> RemoteCamera:
    return MockCamera(settings) if settings.mock_camera else RemoteCamera(settings)
