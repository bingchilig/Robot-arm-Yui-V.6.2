from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class SerialConfig:
    port: str
    baudrate: int = 115200
    timeout_s: float = 0.05


class SerialInterface:
    def __init__(self, config: SerialConfig) -> None:
        self.config = config
        self._serial = None
        self._thread: threading.Thread | None = None
        self._running = threading.Event()
        self._lines: "queue.Queue[str]" = queue.Queue(maxsize=1000)
        self._write_lock = threading.Lock()

    @property
    def is_connected(self) -> bool:
        return bool(self._serial and getattr(self._serial, "is_open", False))

    def connect(self) -> None:
        try:
            import serial  # type: ignore
        except ImportError as exc:
            raise RuntimeError("pyserial is required. Install it with `pip install pyserial`.") from exc

        port = self.config.port
        if not port or port.upper() == "AUTO":
            port = self._find_arduino_port()
        if not port:
            raise RuntimeError("No Arduino serial port found. Set ROBOT_SERIAL_PORT or pass --port.")

        self._serial = serial.Serial(
            port=port,
            baudrate=self.config.baudrate,
            timeout=self.config.timeout_s,
            write_timeout=0.5,
        )
        time.sleep(2.0)
        self._running.set()
        self._thread = threading.Thread(target=self._reader_loop, name="serial-reader", daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._running.clear()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        if self._serial and getattr(self._serial, "is_open", False):
            self._serial.close()

    def write_line(self, line: str) -> None:
        if not self.is_connected:
            raise RuntimeError("Serial port is not connected.")
        payload = line.rstrip("\r\n") + "\n"
        with self._write_lock:
            self._serial.write(payload.encode("ascii", errors="ignore"))
            self._serial.flush()

    def read_available(self) -> list[str]:
        lines: list[str] = []
        while True:
            try:
                lines.append(self._lines.get_nowait())
            except queue.Empty:
                break
        return lines

    def _reader_loop(self) -> None:
        while self._running.is_set() and self._serial is not None:
            try:
                raw = self._serial.readline()
            except Exception:
                time.sleep(0.05)
                continue
            if not raw:
                continue
            line = raw.decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            try:
                self._lines.put_nowait(line)
            except queue.Full:
                _ = self._lines.get_nowait()
                self._lines.put_nowait(line)

    @staticmethod
    def _find_arduino_port() -> str:
        try:
            from serial.tools import list_ports  # type: ignore
        except ImportError:
            return ""

        candidates: Iterable[object] = list_ports.comports()
        scored: list[tuple[int, str]] = []
        for port in candidates:
            description = f"{getattr(port, 'description', '')} {getattr(port, 'manufacturer', '')}".lower()
            device = str(getattr(port, "device", ""))
            score = 0
            for token in ("arduino", "wch", "ch340", "usb serial", "usb-serial"):
                if token in description:
                    score += 10
            if device.upper().startswith("COM") or "/dev/tty" in device:
                score += 1
            scored.append((score, device))
        scored.sort(reverse=True)
        return scored[0][1] if scored else ""

