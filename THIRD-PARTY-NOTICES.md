# Third-party notices

This repository contains **no** third-party source code or binaries. Everything
is downloaded by the scripts at build time. The notices below apply to the
components the labs build.

## 1. Software built by the labs (fetched at build time)

| Component | Version used | Upstream | License |
|---|---|---|---|
| crosstool-NG | 1.29.0 | https://crosstool-ng.github.io/ | GPL-2.0 |
| musl libc | 1.2.6 | https://musl.libc.org/ | MIT |
| binutils | 2.47 | https://www.gnu.org/software/binutils/ | GPL-3.0 |
| GCC | 16.2.0 | https://gcc.gnu.org/ | GPL-3.0 with runtime exception |
| U-Boot | v2023.01 | https://source.denx.de/u-boot/u-boot | GPL-2.0+ |
| Linux kernel | 6.1.193 (linux-6.1.y) | https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git | GPL-2.0-only |
| BusyBox | 1.38.0 | https://busybox.net/ | GPL-2.0 |
| Buildroot | 2023.02.11 | https://buildroot.org/ | GPL-2.0+ (build system) |
| zlib | 1.3.1 | https://zlib.net/ | zlib license |
| GDB / gdbserver | 14.2 | https://www.gnu.org/software/gdb/ | GPL-3.0 |
| QEMU | 6.2.0 | https://www.qemu.org/ | GPL-2.0 |
| ncurses | 6.4 (Buildroot) | https://invisible-island.net/ncurses/ | X11-style |
| squashfs-tools | distribution package | https://github.com/plougher/squashfs-tools | GPL-2.0+ |

Distribution of any firmware image built from these components must comply with
their licenses — in particular GPL-2.0 for U-Boot, the kernel and BusyBox
(source availability on redistribution, including any local patches).

## 2. Local patches

- `logs/07-buildroot/patches/0001-allow-newer-gcc.patch` — a two-line
  compatibility tweak applied to Buildroot 2023.02.11 so that the host GCC
  version check accepts a newer compiler. Distributed under the same
  GPL-2.0+ terms as Buildroot itself.

## 3. Documentation

- File paths, host names, user names, MAC addresses and filesystem UUIDs in
  `logs/` were replaced with neutral placeholders before publication.
  See `docs/sanitization-log.md`. The substitutions do not alter commands or
  command output semantics.
