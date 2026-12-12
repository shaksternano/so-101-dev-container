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

## Finding the arms in the container

The arms appear in the container as `/dev/ttyACM0` and `/dev/ttyACM1`, numbered in the order they were attached. Run `lerobot-find-port` in the container to check which port belongs to which arm.
