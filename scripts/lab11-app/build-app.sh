#!/bin/bash
# Lab 11 - application development: cross-compile a user-space program,
# install it into the target filesystem and rebuild the SD image.
# Prereq: sdrootfs tree at $BASE/build/sdrootfs, sd.img with p2 = 8 MiB root, p3 = ext4 data.
set -euo pipefail
BASE="${BASE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
TC="${TOOLCHAIN:-$HOME/x-tools/arm-training-linux-musleabihf}/bin"
export PATH=$TC:$PATH
SRC=$BASE/labs/lab11/app.c
OUT=$BASE/build/lab11
mkdir -p "$OUT"
cp -f "$SRC" "$OUT/app.c"

echo "== cross compile (debug and release) =="
arm-linux-gcc -O0 -g3 -Wall -Wextra -o "$OUT/app-dbg" "$OUT/app.c"
arm-linux-gcc -Os -Wall -Wextra -o "$OUT/app" "$OUT/app.c"
arm-linux-strip --strip-unneeded "$OUT/app"
ls -l "$OUT/app" "$OUT/app-dbg"
file "$OUT/app" "$OUT/app-dbg"
sha256sum "$OUT/app" "$OUT/app-dbg"

echo "== host smoke test with qemu-arm =="
SYSROOT="${TOOLCHAIN:-$HOME/x-tools/arm-training-linux-musleabihf}/arm-training-linux-musleabihf/sysroot"
qemu-arm -L "$SYSROOT" "$OUT/app" --demo | tail -3

echo "== install stripped release into the read-only squashfs root =="
install -m 0755 "$OUT/app" "$BASE/build/sdrootfs/usr/bin/app"
install -m 0755 "$BASE/build/gdb-arm-static/gdbserver/gdbserver" "$BASE/build/sdrootfs/usr/bin/gdbserver" 2>/dev/null || true

echo "== rebuild rootfs.squashfs and write it to sd.img p2 =="
rm -f "$BASE/images/rootfs.squashfs"
mksquashfs "$BASE/build/sdrootfs" "$BASE/images/rootfs.squashfs" -noappend -comp gzip -b 131072 | tail -3
SZ=$(stat -c %s "$BASE/images/rootfs.squashfs")
echo "rootfs.squashfs = $SZ bytes"
[ "$SZ" -lt 8388608 ] || { echo "ERROR: squashfs exceeds p2 (8 MiB)"; exit 1; }
sha256sum "$BASE/images/rootfs.squashfs"
dd if="$BASE/images/rootfs.squashfs" of="$BASE/images/sd.img" bs=512 seek=133120 conv=notrunc status=none
sync

echo "== put debug artifacts on the writable ext4 data partition (p3) =="
mkdir -p /mnt/p3
mountpoint -q /mnt/p3 && umount /mnt/p3
mount -o loop,offset=$((149504*512)) "$BASE/images/sd.img" /mnt/p3
mkdir -p /mnt/p3/lab11
cp -f "$OUT/app-dbg" "$OUT/app.c" /mnt/p3/lab11/
chmod 0755 /mnt/p3/lab11/app-dbg
sync; ls -l /mnt/p3/lab11; df -h /mnt/p3 | tail -1
umount /mnt/p3
echo "lab11 image build done"