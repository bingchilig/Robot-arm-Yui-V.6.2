from __future__ import annotations

import argparse
import time

import _bootstrap  # noqa: F401

from src.act_policy import ACTPolicyRunner
from src.config import get_settings
from src.remote_camera import create_camera
from src.robot import create_robot
from src.safety import SafetyFilter


def main() -> int:
    import cv2  # type: ignore

    parser = argparse.ArgumentParser(description="Run ACT policy inference on the follower arm.")
    parser.add_argument("--camera-source")
    parser.add_argument("--port")
    parser.add_argument("--policy-path")
    parser.add_argument("--device")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--mock-robot", action="store_true")
    parser.add_argument("--mock-camera", action="store_true")
    parser.add_argument("--action-scale", type=float)
    parser.add_argument("--max-delta", type=float)
    args = parser.parse_args()

    settings = get_settings().with_overrides(
        camera_source=args.camera_source,
        serial_port=args.port,
        policy_path=args.policy_path,
        device=args.device,
        mock_robot=True if args.mock_robot else None,
        mock_camera=True if args.mock_camera else None,
        inference_action_scale=args.action_scale,
        max_delta_per_step=args.max_delta,
        control_mode="python_bridge",
    )
    if not 0.0 < settings.inference_action_scale <= 1.0:
        parser.error("--action-scale must be greater than 0 and at most 1.")
    if settings.max_delta_per_step <= 0.0:
        parser.error("--max-delta must be greater than 0.")
    robot = create_robot(settings)
    camera = create_camera(settings)
    safety = SafetyFilter(settings)
    policy = ACTPolicyRunner(settings, dry_run_without_policy=args.dry_run)

    robot.connect()
    robot.set_mode("serial")
    camera.connect()
    policy.load()
    paused = not args.dry_run
    if paused:
        print("PAUSED. Focus the camera window and press ENTER or R to start model control.")
    else:
        print("Dry-run inference started; no action commands will be sent.")
    print("Q/ESC quits, E emergency-stops, ENTER/R resumes, H homes.")

    next_t = time.monotonic()
    last_print = 0.0
    try:
        while True:
            now = time.monotonic()
            if now < next_t:
                time.sleep(min(0.005, next_t - now))
                continue
            next_t += 1.0 / max(settings.inference_hz, 1)

            robot.update()
            frame = camera.read()
            if frame is None or camera.frame_age_s is None or camera.frame_age_s > settings.max_frame_age_s:
                print("Skipping action: camera frame unavailable or stale.")
                continue

            state = robot.get_state()
            predicted = None
            filtered = list(state)
            if not paused:
                try:
                    predicted = policy.select_action(frame.image, state)
                    filtered = safety.filter_action(
                        predicted.action,
                        current_state=state,
                        scale=settings.inference_action_scale,
                    )
                    if not args.dry_run:
                        robot.send_action(filtered)
                except Exception as exc:
                    robot.emergency_stop()
                    safety.emergency_stop()
                    raise RuntimeError(f"Inference failed and emergency stop was sent: {exc}") from exc

            if now - last_print > 1.0:
                if paused:
                    print(f"PAUSED state={[round(v, 1) for v in state]}")
                else:
                    print(
                        f"state={[round(v, 1) for v in state]} "
                        f"pred={[round(v, 1) for v in predicted.action]} "
                        f"filtered={[round(v, 1) for v in filtered]} "
                        f"latency={predicted.latency_s * 1000:.1f}ms source={predicted.source}"
                    )
                last_print = now

            preview = frame.image.copy()
            status_text = "PAUSED" if paused else ("DRY RUN" if args.dry_run else "ACT INFERENCE")
            cv2.putText(preview, status_text, (16, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 220, 120), 2)
            if paused:
                cv2.putText(preview, "ENTER: START   H: HOME   Q: QUIT", (16, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
            cv2.imshow("ACT Inference", preview)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q"), ord("Q")):
                break
            if key in (ord("e"), ord("E")):
                robot.emergency_stop()
                safety.emergency_stop()
                policy.reset()
                paused = True
                print("EMERGENCY STOP")
            if key in (10, 13, ord("r"), ord("R")):
                robot.resume()
                safety.reset(robot.get_state())
                policy.reset()
                paused = False
                print("RESUME")
            if key in (ord("h"), ord("H")):
                if args.dry_run:
                    print("HOME ignored in dry-run mode")
                else:
                    robot.home()
                    safety.reset(settings.home_pose)
                    policy.reset()
    finally:
        camera.release()
        robot.close()
        cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
