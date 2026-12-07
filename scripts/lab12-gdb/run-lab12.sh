#!/bin/bash
# Lab 12 - remote debugging over TCP: gdbserver on the target, cross gdb on the
# host, QEMU user-mode networking with hostfwd 127.0.0.1:12345 -> guest:2345.
set -euo pipefail
BASE="${BASE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
LOGD=$BASE/logs/08-app-debug
DRV=$LOGD/20-lab12-session.log
SLOG=$LOGD/21-lab12-target-serial.log
GLOG=$LOGD/22-lab12-gdb-session.log
GDBSCRIPT=$BASE/labs/lab12/lab12.gdb
FIFO=$LOGD/.lab12.in
mkdir -p "$LOGD"
rm -f "$FIFO" "$DRV" "$SLOG" "$GLOG"; mkfifo "$FIFO"
pkill -f qemu-system-arm 2>/dev/null || true; sleep 2

( exec 3>"$FIFO"; sleep 400 ) & HOLD=$!
qemu-system-arm -M vexpress-a9 -m 128M -display none -serial stdio \
  -drive file=$BASE/images/sd.img,format=raw,if=sd \
  -kernel $BASE/build/u-boot/u-boot \
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:12345-:2345 \
  -net nic,model=lan9118,netdev=net0 < "$FIFO" > "$SLOG" 2>&1 &
QPID=$!
sleep 3; kill -0 $QPID 2>/dev/null || { echo "QEMU died"; cat "$SLOG"; exit 1; }
for i in $(seq 1 70); do grep -q 'rcS: pseudo filesystems mounted' "$SLOG" && break; sleep 1; done
sleep 2
send() { echo "$1" > "$FIFO"; sleep 4; }

echo "=== lab12 remote debugging session $(date -Is) ===" | tee "$DRV"
send 'uname -a'
send 'ifconfig eth0 10.0.2.15 netmask 255.255.255.0 up'
send 'ifconfig eth0 | head -2'
send 'ping -c 2 10.0.2.2'
send '/usr/bin/gdbserver --version'
# musl cannot resolve an empty host name, so bind explicitly to the guest address
send 'gdbserver 10.0.2.15:2345 /data/lab11/app-dbg --demo >/tmp/gs.log 2>&1 </dev/null &'
sleep 4
send 'cat /tmp/gs.log'
send 'netstat -ltn'

echo "=== host gdb session ===" | tee -a "$DRV"
set +e
# lab12.gdb carries @APP_DBG@ / @SYSROOT@ placeholders so the repo stays path-agnostic
GDBSCRIPT_RUN=$BASE/build/lab12-run.gdb
sed -e "s|@APP_DBG@|$BASE/build/lab11/app-dbg|" \
    -e "s|@SYSROOT@|${TOOLCHAIN:-$HOME/x-tools/arm-training-linux-musleabihf}/arm-training-linux-musleabihf/sysroot|" \
    "$GDBSCRIPT" > "$GDBSCRIPT_RUN"
gdb-multiarch -batch -x "$GDBSCRIPT_RUN" > "$GLOG" 2>&1
GEXIT=$?
set -e
echo "GDB_EXIT_CODE=$GEXIT" | tee -a "$DRV"

sleep 2
send 'cat /tmp/gs.log'
send 'poweroff -f'
sleep 5
kill $QPID 2>/dev/null || true; sleep 1; kill $HOLD 2>/dev/null || true
rm -f "$FIFO"; pkill -f qemu-system-arm 2>/dev/null || true
echo "gdbserver-side log: $SLOG"; echo "gdb transcript: $GLOG"
exit $GEXIT