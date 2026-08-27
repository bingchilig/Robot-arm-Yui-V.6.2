from __future__ import annotations

import argparse
import time

import _bootstrap  # noqa: F401

from src.config import get_settings
from src.dataset_manager import DatasetManager
from src.dataset_validator import DatasetValidator
from src.recorder import Recorder
from src.remote_camera import create_camera
from src.robot import create_robot
from src.safety import SafetyFilter
from src.teleoperation import TeleoperationController


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Automatic imitation-learning dataset recorder.")
    parser.add_argument("--camera-source", help="RTSP/HTTP/MJPEG/OpenCV camera source.")
    parser.add_argument("--port", help="Arduino serial port. Use AUTO to auto-detect.")
    parser.add_argument("--dataset-name", help="Dataset folder name under data/.")
    parser.add_argument("--task", help="Natural-language task string.")
    parser.add_argument("--hz", type=int, help="Dataset recording rate.")
    parser.add_argument("--control-mode", choices=["python_bridge", "arduino_teleop"], help="Teleop control path.")
    parser.add_argument("--mock-robot", action="store_true", help="Use simulated robot telemetry.")
    parser.add_argument("--mock-camera", action="store_true", help="Use generated camera frames.")
    parser.add_argument("--disable-lerobot", action="store_true", help="Only save raw episodes.")
    return parser.parse_args()


def draw_overlay(image, lines: list[str], recording: bool):
    import cv2  # type: ignore

    output = image.copy()
    cv2.rectangle(output, (0, 0), (output.shape[1], 138), (0, 0, 0), -1)
    color = (0, 0, 255) if recording else (0, 220, 120)
    for i, line in enumerate(lines):
        y = 28 + i * 22
        cv2.putText(output, line, (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.62, color if i == 0 else (240, 240, 240), 2)
    if recording:
        cv2.circle(output, (output.shape[1] - 36, 32), 10, (0, 0, 255), -1)
        cv2.putText(output, "REC", (output.shape[1] - 92, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 0, 255), 2)
    return output


def blank_frame():
    import numpy as np

    return np.zeros((480, 640, 3), dtype=np.uint8)


def main() -> int:
    import cv2  # type: ignore

    args = parse_args()
    settings = get_settings().with_overrides(
        camera_source=args.camera_source,
        serial_port=args.port,
        dataset_name=args.dataset_name,
        task=args.task,
        recording_hz=args.hz,
        control_mode=args.control_mode,
        mock_robot=True if args.mock_robot else None,
        mock_camera=True if args.mock_camera else None,
        lerobot_enabled=False if args.disable_lerobot else None,
    )

    manager = DatasetManager(settings)
    manager.initialize()
    validator = DatasetValidator(settings)
    recorder = Recorder(settings)
    safety = SafetyFilter(settings)
    teleop = TeleoperationController(settings, safety)
    robot = create_robot(settings)
    camera = create_camera(settings)

    print("Connecting Arduino...")
    robot.connect()
    teleop.configure_robot(robot)
    print("Connecting remote camera...")
    camera.connect()
    print("WAITING FOR EPISODE")
    print("SPACE=start/save toggle  ENTER=start/save toggle")
    print("BACKSPACE=discard+home+follow  5/E=discard+emergency hold  D=discard  R=resume  Q/ESC=quit")

    running = True
    recording = False
    hold_state: str | None = None
    last_sample = None
    next_control_t = time.monotonic()
    next_record_t = time.monotonic()
    pending_message = "NO REC - ENTER TO START"

    def discard_active_episode(reason: str) -> bool:
        nonlocal recording
        if not recording:
            return False
        paths = recorder.discard()
        manager.discard_episode(paths, reason=reason)
        recording = False
        print(f"DISCARDED CURRENT EPISODE ({reason})")
        return True

    def begin_new_episode() -> None:
        nonlocal recording, hold_state, next_record_t, pending_message
        if recording:
            return
        for count in (3, 2, 1):
            print(count)
            time.sleep(0.35)
        if hold_state is not None:
            robot.resume()
            robot.set_mode(settings.control_mode)
            safety.reset(robot.get_state())
            hold_state = None
        paths = manager.begin_episode()
        recorder.start(paths)
        safety.reset(robot.get_state())
        next_record_t = time.monotonic()
        recording = True
        pending_message = "REC"
        print(f"REC EPISODE {paths.episode_index:06d}")

    def save_active_episode() -> None:
        nonlocal recording, pending_message
        if not recording:
            return
        pending_message = "VALIDATING..."
        print("VALIDATING...")
        paths = recorder.finish()
        recording = False
        validation = validator.validate(paths)
        if validation.valid:
            print("SAVING...")
            result = manager.commit_episode(paths, validation)
            pending_message = f"SAVED EPISODE {result.episode_index:06d} ({result.lerobot_status})"
            print(pending_message)
        else:
            rejected_path = manager.reject_episode(paths, validation)
            pending_message = "VALIDATION FAILED - EPISODE REJECTED"
            print(pending_message)
            print("\n".join(validation.errors))
            print(f"Rejected data moved to: {rejected_path}")

    try:
        while running:
            now = time.monotonic()
            if now < next_control_t:
                time.sleep(min(0.005, next_control_t - now))
                continue
            next_control_t += 1.0 / max(settings.control_hz, 1)

            try:
                last_sample = teleop.step(robot)
            except Exception as exc:
                pending_message = f"CONTROL ERROR: {exc}"

            frame = camera.read()
            frame_age = camera.frame_age_s
            image = frame.image if frame is not None else blank_frame()

            if recording and now >= next_record_t and last_sample is not None:
                recorder.add(frame, last_sample.state, last_sample.action, last_sample.raw_master_adc)
                next_record_t += 1.0 / max(settings.recording_hz, 1)

            state = last_sample.state if last_sample else settings.home_pose
            status = "RECORDING" if recording else ({"EMERGENCY HOLD": "E-HOLD"}.get(hold_state, hold_state) or "READY")
            camera_status = "CONNECTED" if camera.is_connected() else "DISCONNECTED"
            frame_age_text = "n/a" if frame_age is None else f"{frame_age * 1000:.0f} ms"
            lines = [
                f"{status}  Episode: {manager.next_episode_index:06d}  Dataset: {manager.total_successful_episodes}",
                f"CAMERA: {camera_status}  FPS: {camera.fps:.1f}  Age: {frame_age_text}",
                f"Frames: {recorder.frame_count}  Skipped: {recorder.skipped_frames}  Time: {recorder.duration_s:.1f}s",
                "Joints: " + " ".join(f"J{i + 1}:{state[i]:.0f}" for i in range(6)),
                pending_message,
            ]
            cv2.imshow("Imitation Dataset Recorder", draw_overlay(image, lines, recording))
            key = cv2.waitKey(1) & 0xFF

            if key in (27, ord("q"), ord("Q")):
                running = False
            elif key in (13, 10):
                if recording:
                    save_active_episode()
                else:
                    begin_new_episode()
            elif key == ord(" "):
                if recording:
                    save_active_episode()
                else:
                    begin_new_episode()
            elif key == 8:
                if hold_state == "EMERGENCY HOLD":
                    pending_message = "E-HOLD - ENTER: RESUME + REC"
                else:
                    discard_active_episode("backspace_home")
                    robot.home()
                    robot.set_mode(settings.control_mode)
                    safety.reset(settings.home_pose)
                    hold_state = None
                    pending_message = "HOME -> TELEOP - NO REC"
                    print(f"HOME THEN TELEOP {list(settings.home_pose)} - NOT RECORDING")
            elif key in (ord("5"), ord("e"), ord("E")):
                discard_active_episode("emergency_stop")
                robot.emergency_stop()
                safety.emergency_stop()
                hold_state = "EMERGENCY HOLD"
                pending_message = "E-HOLD - ENTER: RESUME + REC"
                print("EMERGENCY HOLD - CURRENT EPISODE DATA DELETED")
            elif key in (ord("d"), ord("D")):
                if discard_active_episode("operator_discard"):
                    pending_message = "DISCARDED - ENTER TO RECORD"
            elif key in (ord("h"), ord("H")):
                discard_active_episode("home_then_teleop")
                robot.home()
                robot.set_mode(settings.control_mode)
                safety.reset(settings.home_pose)
                hold_state = None
                pending_message = "HOME -> TELEOP - NO REC"
            elif key in (ord("r"), ord("R")):
                robot.resume()
                robot.set_mode(settings.control_mode)
                safety.reset(robot.get_state())
                hold_state = None
                pending_message = "NO REC - ENTER TO START"
    finally:
        if recording:
            paths = recorder.discard()
            manager.discard_episode(paths, reason="aborted_on_exit")
        camera.release()
        robot.close()
        cv2.destroyAllWindows()

    summary = manager.summary()
    print("\nDataset Summary")
    print(f"Total successful episodes: {summary['total_successful_episodes']}")
    print(f"Total rejected episodes: {summary['total_rejected_episodes']}")
    print(f"Total frames: {summary['total_frames']}")
    print(f"Average duration: {summary['average_duration_s']:.1f} sec")
    print(f"Average recording FPS: {summary['average_recording_fps']:.1f}")
    print(f"Dataset path: {summary['dataset_path']}")
    print(f"LeRobot dataset status: {summary['lerobot_status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
