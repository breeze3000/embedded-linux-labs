# 实验 10 —— Buildroot 构建完整系统（Buildroot）

平台：QEMU `vexpress-a9`，Buildroot **2023.02.11**，外部 musl 工具链复用 P1 的
`arm-training-linux-musleabihf`（GCC 16.2.0 / binutils 2.47 / musl 1.2.6）。
日志目录：`logs/07-buildroot/`。源码 tarball `buildroot-2023.02.11.tar.gz`（sha256 见 `03-tarball-sha256.txt`）。

## 1. 配置要点（06-defconfig.log）

| 配置项 | 值 |
|---|---|
| `BR2_TOOLCHAIN_EXTERNAL_MUSL` / `BR2_TOOLCHAIN_EXTERNAL_CUSTOM_MUSL` | y（外部自定义 musl 工具链，不重编工具链） |
| `BR2_TOOLCHAIN_GCC_AT_LEAST` | 12 |
| `BR2_TOOLCHAIN_HEADERS_AT_LEAST` | 6.1 |
| `BR2_PRIMARY_SITE` | `https://sources.buildroot.net` |
| `BR2_INIT_BUSYBOX` | y |
| `BR2_LINUX_KERNEL` | y（内核由 Buildroot 编译） |
| `BR2_TARGET_ROOTFS_EXT2` / `BR2_TARGET_ROOTFS_TAR` | y |

**关键补丁**（05-gcc-check-patch.log）：`toolchain/helpers.mk` 原先要求 GCC 主版本严格等于
`BR2_TOOLCHAIN_GCC_AT_LEAST`（12），实际工具链为 GCC 16.2.0 会直接判错退出。改为只比较主版本"不低于"，
并行比较，避免 Buildroot 因 GCC 版本过高拒绝构建。

## 2. 产物（08-artifacts.txt，2026-12-06T21:41）

| 文件 | 大小 |
|---|---|
| `zImage` | 5,524,752 B |
| `vexpress-v2p-ca9.dtb` | 14,081 B |
| `rootfs.ext2` | 125,829,120 B（128 MiB） |
| `rootfs.tar` | 4,065,280 B |

## 3. SD 镜像（09-sd-image.log）

`images/sd-buildroot.img` = 1,073,741,824 B，msdos 分区表：

| 分区 | 起止 | 大小 | 文件系统 | 内容 |
|---|---|---|---|---|
| p1 | 1 MiB–65 MiB | 64 MiB | fat16（boot, lba） | `zImage` + `vexpress-v2p-ca9.dtb` + `uboot.env` |
| p2 | 65 MiB–193 MiB | 128 MiB | ext2 | Buildroot rootfs |
| p3 | 193 MiB–1024 MiB | 831 MiB | ext4 | 数据区（预留，本次未挂载） |

镜像 sha256 `572bf660…54e98`。写卡用 `losetup --partscan` + `mkfs` + `cp`，完成后 `losetup -d` 释放。

## 4. U-Boot 与启动（10-uboot-env.log、11/12/13）

```
setenv bootargs 'console=ttyAMA0 root=/dev/mmcblk0p2 rootwait rw'
setenv bootcmd 'fatload mmc 0:1 0x61000000 zImage; fatload mmc 0:1 0x62000000 vexpress-v2p-ca9.dtb; bootz 0x61000000 - 0x62000000'
saveenv      # Saving Environment to FAT... OK
```

启动证据：

```
Kernel command line: console=ttyAMA0 root=/dev/mmcblk0p2 rootwait rw
EXT4-fs (mmcblk0p2): mounted filesystem without journal. Quota mode: disabled.
VFS: Mounted root (ext4 filesystem) on device 179:2.
Welcome to Buildroot
buildroot-vexpress login:
```

登录后 `uname -a`、`busybox --help`、`/proc/cpuinfo`、`ls /`、`/etc/inittab` 均正常输出；
`/etc/inittab` 中 `ttyAMA0::respawn:/sbin/getty -L ttyAMA0 0 vt100` 提供串口登录。

## 5. 网络验证（12/13-qemu-net-console.log）

- `smsc911x 4e000000.ethernet eth0: MAC Address: 52:54:00:00:00:01`
- `ifconfig eth0` → `inet addr:192.168.0.100  Mask:255.255.255.0`
- `ip route` → `default via 192.168.0.1 dev eth0`
- `ping -c 3 192.168.0.1` → 3 packets transmitted, 3 received, **0% packet loss**（avg 5.262 ms）
- `ping -c 2 114.114.114.114` → 2 transmitted, 0 received, **100% packet loss**：WSL 侧 NAT 不转发 ICMP 到外网，网关可达即说明链路正常；DHCP 未启用，IP 由内核 `ip=` 或静态配置给出。

**注意**：首次启动（11-qemu-boot-console.log）未给 QEMU 加 `-net`，控制台出现
`Starting network: ip: can't find device 'eth0'`；补 `-net` 后（12/13）网卡正常识别，属预期差异，非 Buildroot 配置缺陷。

## 6. Buildroot 与手工构建对比

| 维度 | 手工构建（P1–P6） | Buildroot（P7） |
|---|---|---|
| 工具链 | Crosstool-NG 自行构建（约 12 GB 中间产物） | 外部已有工具链，`BR2_TOOLCHAIN_EXTERNAL_*` 直接复用，不重编 |
| 内核 | 手工 `make zImage dtbs`，自行选 defconfig 与选项 | `BR2_LINUX_KERNEL=y`，版本与 defconfig 由 Buildroot 管理 |
| 用户空间 | 手工编译 BusyBox + 手写 `rcS`/inittab | `BR2_INIT_BUSYBOX` + `BR2_PACKAGE_BUSYBOX`，自动生成 init 与 `/etc/inittab` |
| 根文件系统 | SquashFS 只读根 + ext4 数据区 + tmpfs 可写区（实验 8） | ext2 单分区（128 MiB），可写、无 journal，`rw` 直接挂载 |
| 镜像组织 | sd.img 手工分区 + `losetup` 写入 | `rootfs.ext2` 产物 + 手工组装 SD 镜像（Buildroot 的 genimage 未启用） |
| 产物体积 | BusyBox + musl 静态约 1.2 MB，SquashFS 745 KB | rootfs.tar 4.07 MB、ext2 128 MiB（未压缩、含 getty 等更多组件） |
| 构建方式 | 逐环节手工命令，每步可控、可单独复盘 | 一条 `make`，配置驱动，可重复、可增量；出错需读 Buildroot 日志 |
| 可维护性 | 步骤透明但易漂移，换机器要重走流程 | `defconfig` 固化整套配置，便于版本化与 CI |
| 适用场景 | 教学演示每个环节、精确定位问题 | 产品化交付、需要包管理与长期维护 |

## 7. 坑与经验

1. **外部工具链 GCC 版本过高会被 Buildroot 拒绝**：`BR2_TOOLCHAIN_GCC_AT_LEAST` 是精确主版本比较，需打补丁或改用匹配工具链。
2. **Buildroot 解包/构建目录不能位于含空格或 TAB 的 PATH 下**（`04-extract-config-probe.log` 明确报错），WSL 默认 PATH 无问题但需注意。
3. **镜像下载限速**：`02-version-list.log` 中 curl 出现超时与 SSL 提前 EOF，改用 `sources.buildroot.net` 作 `BR2_PRIMARY_SITE` 后稳定。
4. **QEMU 是否带 `-net` 决定 eth0 是否存在**，网络验证必须显式加参数，否则 `ip:` 报错容易被误判为配置错误。
5. **ext2 无 journal**：Buildroot 默认 ext2，异常掉电后无 journal 回放，与实验 8 的 ext4 `/data` 形成对照。
