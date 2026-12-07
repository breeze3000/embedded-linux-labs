# Lab 6 — Tiny embedded system with BusyBox (NFS root)

Date: 2026-12-06T17:01:08+08:00
Host: WSL2 Ubuntu-22.04 / qemu-system-arm vexpress-a9
Toolchain: /home/user/x-tools/arm-training-linux-musleabihf (arm-linux-gcc 16.2.0, musl 1.2.6)
Kernel: /home/user/embedded-linux-labs/images/zImage-6.1.193-vexpress + vexpress-v2p-ca9-6.1.193.dtb (Linux 6.1.193+)
Root filesystem: /home/user/embedded-linux-labs/nfsroot exported over NFSv3/TCP

## 1. BusyBox

| Item | Value |
|---|---|
| Version | v1.38.0  (complete: BusyBox v1.38.0) |
| Source | busybox-1.38.0.tar.bz2 (sha256 34f9ea6ff8636f2c9241153b9114eefa9e65674a45318ae1ef95bb5f31c53bb2) |
| Build tree | /home/user/embedded-linux-labs/build/busybox-1.38.0 |
| Config | defconfig + CONFIG_STATIC=y, CONFIG_FEATURE_EDITING=y, CONFIG_FEATURE_TAB_COMPLETION=y, CONFIG_INIT=y, CONFIG_FEATURE_USE_INITTAB=y, CONFIG_TC off (889 =y options) |
| Config snapshot | /home/user/embedded-linux-labs/logs/04-busybox-nfs/busybox-1.38.0-static.config |
| Binary | /home/user/embedded-linux-labs/nfsroot/bin/busybox, 1242276 bytes, ELF 32-bit LSB ARM EABI5, statically linked, stripped |
| sha256 | 399f86795381538a800c2b8549adc1f10ff5099a4a6146dde520af4341dee7e3 |
| Install | make CONFIG_PREFIX=/home/user/embedded-linux-labs/nfsroot install -> 413 applets/symlinks, 435 entries total |

## 2. NFS export

/etc/exports (backup: /etc/exports.bak-20261206-165656):
```
/home/user/embedded-linux-labs/nfsroot 192.168.0.100(rw,no_root_squash,no_subtree_check)
```
exportfs -v:
```
/home/user/embedded-linux-labs/nfsroot
		192.168.0.100(sync,wdelay,hide,no_subtree_check,sec=sys,rw,secure,no_root_squash,no_all_squash)
```
nfs-kernel-server: active   showmount: /home/user/embedded-linux-labs/nfsroot 192.168.0.100

## 3. rootfs structure

```
## depth<=2 (excluding applet symlinks in bin/sbin/usr)
.
./bin
./dev
./etc
./etc/init.d
./lib
./proc
./root
./run
./sbin
./sys
./tmp
./usr
./usr/bin
./usr/sbin
./var
./var/log
./var/run
./var/www
./www

## real files (non symlink, non applet)
```

Created by hand (non-BusyBox content):

| Path | Purpose |
|---|---|
| /dev, /proc, /sys, /tmp, /run | mount points for devtmpfs, proc, sysfs, tmpfs (/tmp mode 1777) |
| /root, /var/log, /var/run, /www, /lib | FHS-complete minimal tree |
| /etc/inittab | ::sysinit -> /etc/init.d/rcS; ttyAMA0::respawn:-/bin/sh (login shell + job control); reboot/umount hooks |
| /etc/init.d/rcS | mounts proc/sysfs/devtmpfs only if absent, mdev -s, sets hostname, starts /usr/sbin/httpd -h /www/ |
| /etc/fstab | proc, sysfs, devtmpfs, tmpfs |
| /etc/passwd, /etc/group | root:x:0:0 |
| /etc/hostname | vexpress |
| /etc/profile | PATH=/bin:/sbin:/usr/bin:/usr/sbin, PS1 with hostname |
| /www/index.html | test page served by BusyBox httpd |

## 4. Boot command sequence (U-Boot, saved in uboot.env on sd.img FAT)

```
setenv ipaddr 192.168.0.100
setenv serverip 192.168.0.1
setenv netmask 255.255.255.0
setenv bootargs console=ttyAMA0 root=/dev/nfs ip=192.168.0.100:192.168.0.1:192.168.0.1:255.255.255.0::eth0:off nfsroot=192.168.0.1:/home/user/embedded-linux-labs/nfsroot,nfsvers=3,tcp rw
saveenv
tftp 0x61000000 zImage
tftp 0x62000000 vexpress-v2p-ca9.dtb
bootz 0x61000000 - 0x62000000
```

## 5. Boot evidence (extract from 07-nfs-boot-session.log)

```
Linux version 6.1.193+ (root@wsl-host) (arm-linux-gcc (crosstool-NG UNKNOWN) 16.2.0, GNU ld (crosstool-NG UNKNOWN) 2.47.20260726) #1 SMP Sun Dec  6 16:12:53 CST 2026
IP-Config: Complete:
VFS: Mounted root (nfs filesystem) on device 0:13.
devtmpfs: mounted
Freeing unused kernel image (initmem) memory: 1024K
rcS: pseudo filesystems mounted, system ready
BusyBox v1.38.0 (2026-12-06 16:55:26 CST) multi-call binary.
```

## 6. Commands verified inside the target shell

| Command | Result |
|---|---|
| /bin/busybox | BusyBox v1.38.0 (2026-12-06 16:55:26 CST) multi-call binary |
| uname -a | Linux vexpress 6.1.193+ #1 SMP ... armv7l GNU/Linux |
| cat /etc/hostname | vexpress |
| ls / | bin dev etc lib linuxrc proc root run sbin sys tmp usr var www |
| cat /proc/cpuinfo | ARMv7 rev 0 (v7l), CPU part 0xc09 (Cortex-A9), neon vfpv3 |
| free | 117344 kB total RAM |
| df -h | 192.168.0.1:/home/user/embedded-linux-labs/nfsroot mounted on / (nfs) |
| mount | / nfs rw,vers=3,proto=tcp ; /dev devtmpfs ; /proc proc ; /sys sysfs |
| ps | PID 1 init, httpd, -/bin/sh visible (procfs works) |
| ifconfig eth0 | inet 192.168.0.100, HWaddr 52:54:00:00:00:01 |
| wget -q -O - http://127.0.0.1/index.html | served BusyBox httpd page |

No "devtmpfs: error mounting -2" and no "No working init found": both expected errors of the
lab manual disappeared after creating /dev and installing BusyBox.

## 7. Artifacts

- Boot driver script: /home/user/embedded-linux-labs/lab/lab6_boot.py (reusable, same pattern as lab5_boot.py)
- Session log: /home/user/embedded-linux-labs/logs/04-busybox-nfs/07-nfs-boot-session.log
- rootfs inventory: /home/user/embedded-linux-labs/logs/04-busybox-nfs/09-rootfs-tree.txt
- Build log: /home/user/embedded-linux-labs/logs/04-busybox-nfs/03-build-static.make.log
- Install log: /home/user/embedded-linux-labs/logs/04-busybox-nfs/04-install.log
- Skeleton log: /home/user/embedded-linux-labs/logs/04-busybox-nfs/05-rootfs-skeleton.log
- Export log: /home/user/embedded-linux-labs/logs/04-busybox-nfs/06-nfs-export.log

## 8. Notes / caveats

- /home/user is mode 0750; nfsd runs as root so the export traverses fine (verified by successful mount).
- U-Boot bootcmd kept as "run distro_bootcmd; run bootflash"; NFS boot is triggered manually with bootz as in lab 5.
- BusyBox is still statically linked (this stage of the lab). Dynamic linking, adding ld-musl-armhf.so.1
  and a shared-library BusyBox comparison belong to the next lab step (lab 6 part 2).
- NFS root writes happen on the host; the target shell created /.ash_history as a side effect.
