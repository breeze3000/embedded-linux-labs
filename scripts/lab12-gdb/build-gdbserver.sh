#!/bin/bash
# Lab 12 - build an ARM gdbserver with the musl cross toolchain.
# Statically linked on purpose: the target rootfs only ships musl libc and no
# libstdc++/libgcc_s, so a dynamic gdbserver would not start on the target.
set -euo pipefail
BASE="${BASE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
TC="${TOOLCHAIN:-$HOME/x-tools/arm-training-linux-musleabihf}/bin"
export PATH=$TC:$PATH
SRC=$BASE/build/gdb-14.2
BLD=$BASE/build/gdb-arm-static
mkdir -p "$BLD"; cd "$BLD"
LDFLAGS="-static" "$SRC/configure" \
  --host=arm-training-linux-musleabihf --target=arm-training-linux-musleabihf \
  --disable-werror --disable-nls --disable-sim \
  --disable-gdb --disable-ld --disable-gas --disable-gprof --disable-gold \
  --disable-libdecnumber
make -j"$(nproc)" all-gdbserver
GS=$BLD/gdbserver/gdbserver
arm-linux-strip --strip-unneeded "$GS"
ls -l "$GS"; file "$GS"; sha256sum "$GS"
install -m 0755 "$GS" "$BASE/build/sdrootfs/usr/bin/gdbserver"
echo "gdbserver installed into sdrootfs/usr/bin (rebuild the image with lab11/build-app.sh)"