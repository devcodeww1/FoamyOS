#!/usr/bin/env bash
# Boot the FoamyOS ISO in QEMU using legacy BIOS and capture a screenshot.
#
# Usage:
#   ./scripts/test-iso-bios.sh [ISO] [WAIT_SECONDS] [SERIAL_LOG] [SCREENSHOT]
#
# While it runs you can watch the display with:
#   python3 scripts/view-qemu.py
#
# Set KEEP_QEMU=1 to leave QEMU running after the screenshot instead of
# quitting, so you can keep interacting with the live desktop over VNC.
set -euo pipefail

ISO=${1:-foamyos-26.3-bios-amd64.iso}
# Software emulation is slow; give GDM and GNOME Shell plenty of time unless
# the caller asks for a different wait.
WAIT=${2:-240}
LOG=${3:-build/qemu-bios.log}
SHOT=${4:-build/qemu-bios.ppm}
VNC_DISPLAY=${VNC_DISPLAY:-1}
MONITOR=/tmp/foamyos-qemu-monitor.sock
KEEP_QEMU=${KEEP_QEMU:-0}

mkdir -p build
rm -f "$LOG" "$SHOT" "$MONITOR"

ACCEL=()
if [ -r /dev/kvm ] && [ -w /dev/kvm ]; then
    ACCEL=(-enable-kvm)
fi

qemu-system-x86_64 \
  "${ACCEL[@]}" \
  -machine pc -m 4096 -smp 4 \
  -cdrom "$ISO" -boot d \
  -vga std -display none \
  -vnc "127.0.0.1:${VNC_DISPLAY}" \
  -serial "file:${LOG}" \
  -monitor "unix:${MONITOR},server,nowait" \
  -no-reboot \
  -daemonize

echo "QEMU running (VNC 127.0.0.1:$((5900 + VNC_DISPLAY)))."
echo "Watch it with: python3 scripts/view-qemu.py"
echo "Waiting ${WAIT}s for boot..."
sleep "$WAIT"

python3 - "$SHOT" "$MONITOR" "$KEEP_QEMU" <<'PY'
import socket
import sys
import time

shot, monitor, keep = sys.argv[1], sys.argv[2], sys.argv[3] == "1"
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.connect(monitor)
s.sendall(f"screendump {shot} -f ppm\n".encode())
time.sleep(1)
if not keep:
    s.sendall(b"quit\n")
s.close()
PY

echo "log:  $LOG"
echo "shot: $SHOT"
if [ "$KEEP_QEMU" = "1" ]; then
    echo "QEMU left running; stop it with:"
    echo "  printf 'quit\\n' | socat - UNIX-CONNECT:$MONITOR"
fi
