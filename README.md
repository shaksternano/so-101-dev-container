# SO-101 Development Container

[Development container](https://containers.dev) for the [SO-101 robot arm](https://huggingface.co/docs/lerobot/en/so101).

## Setup

1. Install [Docker](https://docs.docker.com/engine/install)
2. Install the [Dev Container CLI](https://github.com/devcontainers/cli):
```sh
npm install -g @devcontainers/cli
```
3. Start and enter the container:
```sh
./devcontainer
```

## Connecting the arms on Windows

Docker on Windows runs inside WSL 2, which can't see USB devices until you pass them through with [usbipd-win](https://github.com/dorssel/usbipd-win).

1. Install usbipd-win:
```powershell
winget install usbipd
```
2. Plug in both arms and list the USB devices from PowerShell:
```powershell
usbipd list
```
   Each arm's driver board shows up as a CH343 serial adapter with the ID `1a86:55d3`. Note the `BUSID` of each one:
```
BUSID  VID:PID    DEVICE                                  STATE
1-7    1a86:55d3  USB-Enhanced-SERIAL CH343 (COM4)        Not shared
1-8    1a86:55d3  USB-Enhanced-SERIAL CH343 (COM3)        Not shared
```
   Both arms have the same ID, so to find out which is the leader and which is the follower, unplug one, run `usbipd list` again and see which bus ID is gone.
3. Share each arm from an administrator PowerShell. You only need to do this once for each bus ID:
```powershell
usbipd bind --busid 1-7
usbipd bind --busid 1-8
```
4. Attach the arms to WSL. You need to do this again whenever WSL restarts or an arm is unplugged:
```powershell
usbipd attach --wsl --busid 1-7
usbipd attach --wsl --busid 1-8
```
   With `--auto-attach`, the command keeps running and attaches the arm again each time it reconnects.

A bus ID belongs to a physical USB port, not to the arm. If you plug an arm into a different port, it gets a new bus ID that you need to bind again, so keep each arm in the same port.

## Connecting cameras on Windows

USB cameras are passed through to WSL the same way as the arms.

1. Plug in the camera and run `usbipd list`. Find the camera by its name, or by the bus ID that appeared since the last time you ran it:
```
BUSID  VID:PID    DEVICE                                  STATE
1-14   2993:0858  icspring camera                         Not shared
```
2. Share it from an administrator PowerShell, then attach it to WSL:
```powershell
usbipd bind --busid 1-14
usbipd attach --wsl --busid 1-14
```

The WSL kernel needs the USB video class driver for the camera to work. Check that it is built in with:
```sh
wsl -e sh -c "zcat /proc/config.gz | grep CONFIG_USB_VIDEO_CLASS="
```
If it prints `CONFIG_USB_VIDEO_CLASS=m`, the driver is a module. Load it with `wsl -u root modprobe uvcvideo`. If it prints nothing, you need to build a [custom WSL kernel](https://learn.microsoft.com/en-us/windows/wsl/wsl-config#configure-global-options-with-wslconfig) with `CONFIG_USB_VIDEO_CLASS=y`.

### Streaming a camera from Windows

Webcam frames often arrive corrupted through usbipd, with shifted or missing blocks, because the camera's video can't keep up with the delay usbipd adds. If that happens, leave the camera on Windows and stream it to the container instead.

1. If the camera is attached to WSL, detach it with `usbipd detach --busid <busid>`.
2. Install ffmpeg with `winget install ffmpeg`, then start the stream and keep its window open:
```powershell
./stream_camera
```
   By default it streams `icspring camera` at 640x480 and 30 fps on port 8090. To change these, pass them in order: `.\stream_camera.bat "camera name" 1280x720 30 8090`. List the camera names with `ffmpeg -hide_banner -list_devices true -f dshow -i dummy`.
3. In the container, use the URL as the camera's `index_or_path`, and leave out `width`, `height` and `fps`, because LeRobot can't set them on a stream:
```sh
--robot.cameras="{ front: {type: opencv, index_or_path: 'http://host.docker.internal:8090/cam.mjpg'}}"
```

Only one program can read the stream at a time. `lerobot-find-cameras` doesn't list it, because it only looks at `/dev/video*`.

## Finding the arms in the container

The arms appear in the container as `/dev/ttyACM0` and `/dev/ttyACM1`, numbered in the order they were attached. Run `lerobot-find-port` in the container to check which port belongs to which arm.

## Finding the cameras in the container

Cameras appear in the container as `/dev/video*` devices. List them with:
```sh
v4l2-ctl --list-devices
```
Run `lerobot-find-cameras opencv` to see the index of each camera and save a test image from it.
