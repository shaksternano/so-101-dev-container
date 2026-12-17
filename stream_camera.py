#!/usr/bin/env python3

# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "numpy",
#     "opencv-python",
#     "pyzmq>=26.2.1,<28",
# ]
# ///

"""Streams a USB camera from Windows to the dev container for LeRobot's ZMQ camera.

Webcams passed through with usbipd deliver corrupted frames, so this captures the camera on
Windows and publishes its frames over ZMQ in the format LeRobot's `zmq` camera reads: a JSON
message holding a base64 JPEG for each camera.

Run it on Windows with:
    uv run stream_camera.py

Then use the camera in the container with:
    --robot.cameras="{ front: {type: zmq, server_address: host.docker.internal, port: 5555,
                               width: 640, height: 480, fps: 30}}"
"""

import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
import time
from functools import partial

import cv2
import zmq

# Flush every message, so they show up straight away when the output goes to a file or pipe.
print = partial(print, flush=True)


def list_video_devices() -> list[str]:
    """Returns the DirectShow video device names, in the order OpenCV numbers them."""
    if shutil.which("ffmpeg") is None:
        sys.exit("ffmpeg not found, so cameras can't be found by name. Install it with: winget install ffmpeg")
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
        capture_output=True,
        text=True,
        errors="replace",
    )
    # Lines look like: [dshow @ 0x...] "Integrated Camera" (video)
    return re.findall(r'"([^"]+)" \((?:[^)]*\bvideo\b[^)]*)\)', result.stderr)


def resolve_camera(camera: str) -> int:
    """Turns a camera name or index into an OpenCV DirectShow index."""
    if camera.isdigit():
        return int(camera)
    devices = list_video_devices()
    if camera not in devices:
        found = "\n".join(f"  {i}: {name}" for i, name in enumerate(devices)) or "  (none)"
        sys.exit(f'Camera "{camera}" not found. Video devices:\n{found}')
    return devices.index(camera)


def open_camera(index: int, width: int, height: int, fps: int, exposure: int | None) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if not cap.isOpened():
        sys.exit(f"Failed to open camera {index}. Is it attached to WSL? Detach it with usbipd detach.")
    # Ask for MJPEG first, because many cameras only reach full frame rate with it.
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_FPS, fps)
    if exposure is not None:
        # Setting an exposure turns auto exposure off.
        cap.set(cv2.CAP_PROP_EXPOSURE, exposure)
    actual = (
        int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        cap.get(cv2.CAP_PROP_FPS),
    )
    if actual[:2] != (width, height):
        print(f"Warning: asked for {width}x{height} but the camera gives {actual[0]}x{actual[1]}.")
    return cap


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--camera", default="icspring camera", help="camera name or OpenCV index")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--port", type=int, default=5555)
    parser.add_argument("--quality", type=int, default=90, help="JPEG quality, 1 to 100")
    parser.add_argument(
        "--exposure",
        type=int,
        help="fixed exposure as a power of 2 in seconds, for example -6 for 1/64 s. "
        "In dim light auto exposure can drop the frame rate, and -6 or lower keeps 30 fps.",
    )
    parser.add_argument("--list", action="store_true", help="list video devices and exit")
    args = parser.parse_args()

    if args.list:
        for i, name in enumerate(list_video_devices()):
            print(f"{i}: {name}")
        return

    index = resolve_camera(args.camera)
    cap = open_camera(index, args.width, args.height, args.fps, args.exposure)

    context = zmq.Context()
    socket = context.socket(zmq.PUB)
    # Keep few frames queued, so a slow reader gets recent frames and not a backlog.
    socket.setsockopt(zmq.SNDHWM, 2)
    socket.setsockopt(zmq.LINGER, 0)
    socket.bind(f"tcp://*:{args.port}")

    print(f'Streaming "{args.camera}" on tcp://host.docker.internal:{args.port}. Press Ctrl+C to stop.')
    frames, last_report = 0, time.monotonic()
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Failed to read a frame, retrying.")
                time.sleep(0.5)
                continue
            # LeRobot's ZMQ camera decodes the JPEG with OpenCV, which gives BGR, and passes it on
            # as RGB without converting it. Swap the channels here so the colours come out right.
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            ok, jpeg = cv2.imencode(".jpg", rgb, [cv2.IMWRITE_JPEG_QUALITY, args.quality])
            if not ok:
                continue
            message = {
                "timestamps": {"camera": time.time()},
                "images": {"camera": base64.b64encode(jpeg).decode("ascii")},
            }
            try:
                socket.send_string(json.dumps(message), zmq.NOBLOCK)
            except zmq.Again:
                pass  # No room in the queue: drop the frame.

            frames += 1
            now = time.monotonic()
            if now - last_report >= 5:
                print(f"{frames / (now - last_report):.1f} fps")
                frames, last_report = 0, now
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        socket.close()
        context.term()


if __name__ == "__main__":
    main()
