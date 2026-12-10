# Licensing

The root license of this repository is the **MIT License**; the full text is in
[`LICENSE`](LICENSE). Copyright (c) 2026 breeze3000.

This page records how the license applies to each part of the repository and
which third-party components the labs build against.

## 1. Lab scripts, logs and documentation — MIT

`scripts/`, `logs/`, `docs/`, `README.md`, `LICENSING.md` and
`THIRD-PARTY-NOTICES.md` were written for this project and are released under
the MIT License reproduced in [`LICENSE`](LICENSE).

If you redistribute this material, keep the copyright notice and the permission
notice from `LICENSE` in all copies or substantial portions.

## 2. Third-party software built by the labs

U-Boot, the Linux kernel, BusyBox, Buildroot, zlib, GDB/gdbserver and the
cross-toolchain components are fetched from their upstream projects at build
time and are **not** committed to this repository. Each keeps its own license;
see `THIRD-PARTY-NOTICES.md` for versions and license identifiers.
