# 实验 8 —— 块文件系统（Filesystems: Block file systems）

平台：QEMU `vexpress-a9`，内核 Linux 6.1.193，U-Boot 2023.01（环境变量存于 FAT 分区 `uboot.env`）。
根文件系统由 **NFS root 迁移到 SD 卡第 2 分区上的只读 SquashFS**，完全脱离网络启动。
日志：`04-lab8-prepare.log`、`05-lab8-sdrootfs.log`、`06-lab8-images.log`、
`07-lab8-sd-boot-session.log`、`08-lab8-sd-reboot-persistence.log`、`09-lab8-data-persistence.log`。

## 1. 前置检查（04）

- `pgrep -a qemu-system-arm` → 无进程；`fuser -v images/sd.img` → 无 holder；`losetup -a` → 无 loop → **镜像独占确认**；
- `sd.img` = 1073741824 字节，DOS 分区表：p1 2048/+131072（type `e`，boot 标志）、p2 133120/+16384（`83`）、p3 149504/+1947648（`83`）；
- 内核已内建 `CONFIG_SQUASHFS=y`、`CONFIG_SQUASHFS_ZLIB=y`、`CONFIG_EXT4_FS=y`、`CONFIG_MMC=y`、
  `CONFIG_MMC_ARMMMCI=y`、`CONFIG_TMPFS=y`、`CONFIG_DEVTMPFS=y` → **无需重编内核**；
- 主机工具就绪：`mksquashfs 4.5`、`unsquashfs`、`mke2fs 1.46.5`、`losetup --partscan`、`dumpe2fs`、`blkid`。

## 2. 构建 SD 根文件系统目录（05）

- 从 NFS rootfs 复制出 `build/sdrootfs`（约 1.4 MiB / 440 个文件），原 init 脚本保留为 `etc/init.d/rcS.nfs-orig`；
- 新 `rcS` 改动（针对只读根）：
  1. 打印 `rcS: root filesystem is read-only SquashFS, setting up writable areas`；
  2. 挂载 `/proc`、`/sys`，必要时挂 `devtmpfs /dev`；
  3. `/run`、`/var/run`、`/var/log`、`/tmp` 挂 tmpfs（`/tmp` 权限 1777）——只读根必须有可写区；
  4. 轮询等待 `/dev/mmcblk0p3` 出现后 `mount -t ext4 -o rw,noatime /dev/mmcblk0p3 /data`；
  5. `mdev -s`、`hostname vexpress`、`/www` 存在则后台起 `httpd`。

## 3. 制作镜像并写入 SD（06）

| 分区 | 内容 | 制作方式 | 结果 |
|---|---|---|---|
| p1（64M） | `zImage` 5525688 B、`vexpress-v2p-ca9.dtb` 14081 B、`uboot.env` 262144 B | 挂载后 `cp` | `vfat`，`LABEL=boot`，`UUID=0000-0000` |
| p2（8M） | 根文件系统 `rootfs.squashfs` 745472 B | `mksquashfs sdrootfs rootfs.squashfs -comp gzip -b 131072` 后 `dd` 写入 | `TYPE=squashfs` |
| p3（951M） | ext4 数据区 + 初始内容 | `mkfs.ext4 -L data` | `ext4`，`LABEL=data`，`UUID=00000000-0000-4000-8000-000000000003` |

SquashFS 超级块（`unsquashfs -s`）：`SQUASHFS 4:0`，gzip 压缩，block size 131072，inode/data/uid-gid/fragment/xattr 全部压缩。
`sd.img` 通过 `losetup -f --show --partscan` 挂出 `/dev/loop0p1..p3` 操作，完毕后 `losetup -d` 释放；分区表校验与前置检查完全一致（未破坏分区）。
p3 初始内容：`README.txt`、`logs/boot-note.txt`（`seeded at 2026-12-06T17:42:09+08:00`）、`upload/`。

## 4. U-Boot 配置（脱离网络的关键）

```
setenv bootargs console=ttyAMA0 root=/dev/mmcblk0p2 rootwait ro
setenv bootcmd 'fatload mmc 0:1 0x61000000 zImage; fatload mmc 0:1 0x62000000 vexpress-v2p-ca9.dtb; bootz 0x61000000 - 0x62000000'
saveenv            # Saving Environment to FAT... OK
reset              # 重启后自动执行上述 bootcmd，全程无 tftp、无 tftp server、QEMU 未挂 -net
```

- `rootwait` 必需：MMC 是异步探测，内核可能先于卡就绪去挂根；
- `ro`：SquashFS 本身只读，显式声明避免内核反复尝试写；
- 本次启动 QEMU **未使用 `-net`**，启动过程没有任何网络参与。

## 5. 启动验证（07 主会话）

```
Loading Environment from FAT... OK
Kernel command line: console=ttyAMA0 root=/dev/mmcblk0p2 rootwait ro
squashfs: version 4.0 (2009/01/31) Phillip Lougher
VFS: Mounted root (squashfs filesystem) readonly on device 179:2.
rcS: root filesystem is read-only SquashFS, setting up writable areas
EXT4-fs (mmcblk0p3): mounted filesystem with ordered data mode.
rcS: /data mounted from /dev/mmcblk0p3 (ext4)
rcS: httpd started on /www
rcS: pseudo filesystems mounted, system ready
root@vexpress:~#
```

`/proc/filesystems` 中可见 `ext4`、`squashfs`、`tmpfs`、`devtmpfs`；`/proc/cmdline` 为 `root=/dev/mmcblk0p2 rootwait ro`。

`cat /proc/mounts`：

```
/dev/root        /         squashfs ro,relatime,errors=continue
devtmpfs         /dev      devtmpfs rw
none             /proc     proc
none             /sys      sysfs
tmpfs            /run      tmpfs rw
tmpfs            /var/run  tmpfs rw
tmpfs            /var/log  tmpfs rw
tmpfs            /tmp      tmpfs rw
/dev/mmcblk0p3   /data     ext4 rw,noatime
```

`df -h`：`/dev/root 768K/768K 100%`（压缩只读镜像，`df` 反映的是解压前蓝本大小）、`/data 917.7M` 可用 854.1M。

功能验证：

| 验证项 | 结果 |
|---|---|
| 写入 `/data`（ext4 可写区） | `echo ... > /data/lab8-write-test.txt` 成功并可回读 |
| `/var/log` 改到 tmpfs | `echo 'upload log line' > /var/log/upload.log` 成功，`mount` 显示 `tmpfs on /var/log` |
| 只读根保护 | `echo x > /ro-root-probe.txt` → `Read-only file system`（exit=1）；`touch /etc/ro-probe` → `Read-only file system` |
| BusyBox | `BusyBox v1.38.0 (2026-12-06 16:55:26 CST) multi-call binary.` |
| 内核 | `Linux vexpress 6.1.193+ #1 SMP ... armv7l GNU/Linux` |
| 身份/主机名 | `uid=0(root) gid=0(root)`、`vexpress` |
| 进程 | `ps` 中 PID 1 = `init`（BusyBox init） |
| Web | `/www/index.html` 存在，httpd 已按 rcS 启动 |
| 分区 | `mmcblk0 1048576 / p1 65536 / p2 8192 / p3 973824` |

## 6. 数据持久性验证（08、09）

- **08 失败项（已记录）**：第一次会话由宿主机 `kill -9` 结束，相当于突然断电且未 flush，`/data/lab8-write-test.txt` 在下次启动时不存在 —— 说明 ext4 页缓存未落盘时数据会丢。
- **09 通过**：会话内 `date > /data/lab8-persist.txt`（追加 `cmdline` 与 `df`）后执行 `sync; reboot -f` 做热重启，第二次启动出现
  `EXT4-fs (mmcblk0p3): recovery complete`（journal 回放），`cat /data/lab8-persist.txt` 三行内容完整保留：
  ```
  Sun Dec  6 11:01:18 UTC 2026
  console=ttyAMA0 root=/dev/mmcblk0p2 rootwait ro
  /dev/mmcblk0p3  917.7M  44.0K  854.1M  0%  /data
  ```
  同时 `/data` 下 `README.txt`、`logs/`、`upload/`、`lost+found/` 均在，`/` 仍为 `squashfs ro`。

## 7. 与讲义/预期的差异与坑

1. **没做 SquashFS 之外的改动**：讲义建议 p3 迁移 `/www/upload/files` 并把上传日志改到 `/var/log/upload.log`；本次 `/www` 仍是只读镜像内的静态页，
   `upload` 目录预置在 ext4 数据区（`/data/upload`），`/var/log` 已 tmpfs 化并按讲义把日志写到 `/var/log/upload.log` 验证通过。
2. **`df /` 显示 100% 属正常**：SquashFS 挂载后总量即镜像大小，只读且不再增长。
3. **只读根必须自备可写区**：`/run /var/run /var/log /tmp` 全部 tmpfs，否则 BusyBox `mdev`、httpd、日志都会失败。
4. **`rootwait` 不能省**：模拟 MMC 探测慢于根挂载，缺它会偶发 `VFS: Cannot open root device`。
5. **U-Boot 环境在 FAT 分区**（实验 3 配置 `ENV_IS_IN_FAT`），因此 `saveenv` 与内核/DTB 在同一个 p1 里，天然做到"整卡自举"。
6. **热重启与断电要区分**：`sync` 后的 `reboot -f` 数据保留；直接杀进程等于拔电，数据丢失属正常文件系统行为，不是镜像损坏。