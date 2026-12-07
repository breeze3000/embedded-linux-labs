#!/bin/bash
# Lab5 reproducible build: Linux stable linux-6.1.y (v6.1.193) for QEMU vexpress-a9
set -eu
BASE="${BASE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
SRC=$BASE/build/linux
export PATH="${TOOLCHAIN:-$HOME/x-tools/arm-training-linux-musleabihf}/bin:$PATH"
export ARCH=arm
export CROSS_COMPILE=arm-linux-
make -C "$SRC" vexpress_defconfig
cd "$SRC"
./scripts/config --disable GCC_PLUGINS --enable DEVTMPFS_MOUNT
make olddefconfig
make -j"$(nproc)" zImage dtbs
ls -l arch/arm/boot/zImage arch/arm/boot/dts/vexpress-v2p-ca9.dtb
