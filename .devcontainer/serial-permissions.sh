#!/bin/sh
# Gives the dialout group read/write access to USB serial devices (the arms) as soon
# as they appear. Docker Desktop's VM has no udev, so the kernel creates them as
# root:root 0600 and membership of dialout alone does not grant access.
# Runs as root. devcontainer.json starts it from postStartCommand.

# Only one copy runs, even if the container's start commands run again.
exec 9>/run/serial-permissions.lock
flock -n 9 || exit 0

fix_permissions() {
    for dev in /dev/ttyACM* /dev/ttyUSB*; do
        [ -c "$dev" ] || continue
        chgrp dialout "$dev" && chmod 0660 "$dev"
    done
}

fix_permissions
while true; do
    # Wakes on any new entry in /dev, and re-checks every 5 seconds anyway in case
    # inotify misses a device. Exit status 1 is an error (2 is a timeout), so wait
    # before retrying instead of spinning.
    inotifywait -qq -t 5 -e create /dev
    [ $? -eq 1 ] && sleep 5
    fix_permissions
done
