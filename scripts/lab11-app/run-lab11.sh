#!/bin/bash
# Lab 11 - run the freshly cross-compiled program on the QEMU target and show
# that the read-only SquashFS root only exposes the stripped binary, while the
# writable ext4 data partition carries the debug build.
set -euo pipefail
BASE="${BASE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
LOGD=$BASE/logs/08-app-debug
LOG=$LOGD/20-lab11-qemu.log
FIFO=$LOGD/.lab11.in
mkdir -p "$LOGD"
rm -f "$FIFO" "$LOG"; mkfifo "$FIFO"
pkill -f qemu-system-arm 2>/dev/null || true; sleep 1

( exec 3>"$FIFO"; sleep 180 ) & HOLD=$!
qemu-system-arm -M vexpress-a9 -m 128M -display none -serial stdio \
  -drive file=$BASE/images/sd.img,format=raw,if=sd \
  -kernel $BASE/build/u-boot/u-boot < "$FIFO" > "$LOG" 2>&1 &
QPID=$!
sleep 3; kill -0 $QPID 2>/dev/null || { echo "QEMU died"; cat "$LOG"; exit 1; }
for i in $(seq 1 70); do grep -q 'rcS: pseudo filesystems mounted' "$LOG" && break; sleep 1; done
sleep 2
send() { echo "$1" > "$FIFO"; sleep 4; }
send 'uname -a'
send 'cat /proc/cmdline'
send 'grep -E " / | /data " /proc/mounts'
send 'ls -l /usr/bin/app /data/lab11'
send '/usr/bin/app --demo; echo APP_EXIT=$?'
send 'poweroff -f'
sleep 4
kill $QPID 2>/dev/null || true; sleep 1; kill $HOLD 2>/dev/null || true
rm -f "$FIFO"; pkill -f qemu-system-arm 2>/dev/null || true
echo "lab11 target run finished, log: $LOG"