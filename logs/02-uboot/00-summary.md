# 实验 3 — Bootloader: U-Boot（QEMU vexpress-a9 / Cortex-A9）

- 执行环境：WSL2 Ubuntu 22.04，内核 6.18.33.2-microsoft-standard-WSL2，QEMU 6.2.0
- 交叉工具链：`/home/user/x-tools/arm-training-linux-musleabihf/bin/arm-linux-gcc`（gcc 16.2.0 / binutils 2.47 / musl 1.2.6）
- 手册依据：`embedded-linux-qemu-labs.pdf` p8–12「Bootloader - U-Boot」
- 执行时间：2026-12-06 15:17–15:32 (+08:00)

## 1. 构建版本与来源

| 项 | 值 |
|---|---|
| U-Boot 版本 | **v2023.01**（`Makefile`: VERSION=2023, PATCHLEVEL=01） |
| 启动横幅 | `U-Boot 2023.01 (Dec 06 2026 - 15:20:58 +0800)` |
| 板级配置 | `vexpress_ca9x4_defconfig`（→ `qemu-system-arm -M vexpress-a9`） |
| 源码目录 | `/home/user/embedded-linux-labs/build/u-boot`（169M） |
| 源码包 | `build/u-boot-v2023.01.tar.gz`，23930466 字节 |
| SHA256 | `6214cfb022f1b99b1a021eae1e09a9671c464bfa012c43e440f49c19e3595c09` |
| 产物 | `u-boot`（ELF 32-bit LSB, ARM EABI5, static-pie, with debug_info, not stripped，4583908 字节）、`u-boot.bin`（567232 字节） |
| 归档副本 | `images/u-boot-vexpress-v2023.01` |

源码获取方式说明（与手册 `git clone` 的差异）：本机 `github.com` 被解析到 127.0.0.1，`git clone https://github.com/u-boot/u-boot` 不可用；
尝试 Denx 官方 Git（`https://source.denx.de/u-boot/u-boot`）浅克隆，在 18M 处因 `RPC failed; curl 92 HTTP/2 stream ... INTERNAL_ERROR`
与 `fatal: early EOF` 中断（`01-uboot-clone.log`）；最终改用官方 GitHub codeload 的 v2023.01 标签 tarball
（`https://codeload.github.com/u-boot/u-boot/tar.gz/refs/tags/v2023.01`）断点续传下载成功，版本与手册要求一致。

## 2. 配置改动（手册指定：环境变量改存 FAT）

默认 `vexpress_ca9x4_defconfig` 下 `CONFIG_ENV_IS_IN_FLASH=y`（环境存 NOR flash，QEMU 下 `saveenv` 无法持久化）。改动：

```
./scripts/config --file .config \
  -d ENV_IS_IN_FLASH \
  -e ENV_IS_IN_FAT \
  --set-str ENV_FAT_INTERFACE "mmc" \
  --set-str ENV_FAT_DEVICE_AND_PART "0:1" \
  --set-str ENV_FAT_FILE "uboot.env" \
  -e CMD_EDITENV \
  -e CMD_BOOTD
make olddefconfig
```

生效结果（`04-uboot-env-config.log`）：

```
CONFIG_ENV_IS_IN_FAT=y
CONFIG_ENV_FAT_INTERFACE="mmc"
CONFIG_ENV_FAT_DEVICE_AND_PART="0:1"
CONFIG_ENV_FAT_FILE="uboot.env"
CONFIG_ENV_SIZE=0x40000
CONFIG_CMD_SAVEENV=y
CONFIG_CMD_EDITENV=y
CONFIG_CMD_BOOTD=y
# CONFIG_ENV_IS_IN_FLASH is not set
```

编译：`make -j$(nproc)`，`BUILD_RC=0`（仅有上游关于该板未使用 `CONFIG_DM_SERIAL` 的迁移提醒，非错误）。

## 3. SD 卡块设备镜像（1 GB，三分区）

镜像：`/home/user/embedded-linux-labs/images/sd.img`，大小 1073741824 字节，DOS 分区表，disk identifier `0x00000000`。

| 分区 | 起始扇区 | 扇区数 | 大小 | 类型 | 格式化 | 标签 / UUID |
|---|---|---|---|---|---|---|
| p1 | 2048 | 131072 | 64 MiB | `0e` W95 FAT16 (LBA)，bootable | `mkfs.vfat -F 16 -n boot` | LABEL=boot，UUID=0000-0000 |
| p2 | 133120 | 16384 | 8 MiB | `83` Linux | `mkfs.ext4 -L rootfs` | LABEL=rootfs，UUID=00000000-0000-4000-8000-000000000002 |
| p3 | 149504 | 1947648 | 951 MiB | `83` Linux | `mkfs.ext4 -L data` | LABEL=data，UUID=00000000-0000-4000-8000-000000000001 |

`fsck.vfat -n` 校验 p1 通过（1 files, 0/32687 clusters）；`losetup -f --show --partscan` 得到的 `/dev/loop0p1..p3` 已全部 `losetup -d` 解除关联（`DETACH_RC=0`）。
QEMU 中以 `-drive file=sd.img,format=raw,if=sd` 接入，U-Boot 侧识别为 `MMC: mmci@5000: 0`，`mmc part` 分区表与上表完全一致。

## 4. 验证证据

### 4.1 `saveenv` 持久化（同一会话 reset 后仍生效，`07-qemu-saveenv-session1.log`）

```
Loading Environment from FAT... Unable to read "uboot.env" from mmc0:1...   <- 首次无 env 文件
=> setenv foo bar
=> printenv foo
foo=bar
=> saveenv
Saving Environment to FAT... OK
=> fatls mmc 0:1
   262144   uboot.env
1 file(s), 0 dir(s)
=> reset
resetting ...
Loading Environment from FAT... OK                                          <- reset 后从 FAT 读回
=> printenv foo
foo=bar
```

### 4.2 跨进程持久化（全新 QEMU 进程，`08-qemu-saveenv-session2.log`）

```
Loading Environment from FAT... OK
=> printenv foo
foo=bar
=> fatls mmc 0:1
   262144   uboot.env
```

### 4.3 镜像文件侧证据（主机直接读 FAT 分区，`12-env-image-evidence.log`）

```
mcopy -n -i sd.img@@1M ::/uboot.env  ->  262144 字节
strings: foo=bar / ipaddr=192.168.0.100 / netmask=255.255.255.0 / serverip=192.168.0.1
mdir: UBOOT~1 ENV 262144  uboot.env ；66 680 832 bytes free
```

### 4.4 网络（TAP）与 TFTP 下载（`11-qemu-tap-tftp.log`）

```
=> ping 192.168.0.1
smc911x: detected LAN9118 controller
Using ethernet@3,02000000 device
host 192.168.0.1 is alive
=> tftp 0x61000000 textfile.txt
TFTP from server 192.168.0.1; our IP address is 192.168.0.100
Loading: ####
	 14.6 KiB/s
done
Bytes transferred = 79 (4f hex)
=> md.b 0x61000000 0x4f
61000000: 48 65 6c 6c 6f 20 66 72 6f 6d 20 42 6f 6f 74 6c  Hello from Bootl
... 内容与 /srv/tftp/textfile.txt 逐字节一致（含时间戳 2026-12-06T15:26:11+08:00）
```

`bdinfo` 确认 DRAM 起始 `0x60000000`（128 MiB），与手册选用 `0x61000000` 作为 TFTP 装载地址一致（`07-...session1.log`）。

## 5. 网络方案：TAP 可行（含 WSL 适配差异）

结论：**TAP 方案在 WSL2 NAT 模式下可行**，U-Boot 与 WSL 主机之间二层互通，TFTP 下载正常。

- 依据：WSL 内核 `tun`/`bridge` 模块均已加载，`iptables nat` 可用，可创建 `tap` + `br0`。
- 主机侧地址：`br0 = 192.168.0.1/24`（与手册一致）；目标侧 `ipaddr=192.168.0.100`、`serverip=192.168.0.1`、`netmask=255.255.255.0`，均已 `saveenv` 存入 FAT 环境。
- QEMU 命令行：`-net tap,ifname=tap0,script=no,downscript=no -net nic,model=lan9118`。
- 与手册的差异（WSL 特有约束）：
  1. 手册用 `-net tap,script=./qemu-myifup` 由 QEMU 以 root 调用脚本；本机实验以普通用户 `user` 运行 QEMU，故改为**先以 root 预建 tap0（`ip tuntap ... user user`）并桥入 br0**，再用 `script=no` 启动，等价实现手册效果。手册形式的 `qemu-myifup` 仍保留在 `images/qemu-myifup` 备用。
  2. WSL2 的 `eth0` 是 NAT 虚拟网卡，`br0` 只能存在于 WSL 内部，**无法将 br0 二层桥接到 Windows 主机或物理局域网**；跨出 WSL 需要 `ip_forward` + `MASQUERADE`（脚本已含），且目标侧须把网关指向 192.168.0.1。因此本实验的 host↔target 通信完全可用，但"目标板直接出现在局域网"在 WSL2 下不可实现（需 Hyper-V 外部虚拟交换机或改用 Windows 侧 TAP）。
  3. 备选（未采用，仅记录）：QEMU 用户态网络 `-netdev user,tftp=/srv/tftp` 可让 U-Boot 通过 DHCP 拿到 10.0.2.15 并使用 QEMU 内置 TFTP；默认 `bootcmd` 的 distro boot 在此模式下已实际尝试 DHCP/TFTP（见 `07-...session1.log` 中 `DHCP client bound to address 10.0.2.15`、`TFTP error: 'Access violation'`），证明链路可用但地址与手册不符，故以 TAP 为主方案。
- 复用脚本：`images/wsl-net-up.sh`（建 br0/tap0 + NAT）、`images/wsl-net-down.sh`（清理）、`images/qemu-myifup`（手册形式）。

## 6. 日志与文件清单

| 文件 | 内容 |
|---|---|
| `logs/02-uboot/00-summary.md` | 本总结 |
| `logs/02-uboot/01-uboot-clone.log` | Denx Git 克隆失败记录 |
| `logs/02-uboot/01-uboot-source-download.log` | codeload tarball 断点续传下载（8 次重试机制，实际 1 次成功，22.8M） |
| `logs/02-uboot/01-uboot-source.log` | 解压与版本核验 |
| `logs/02-uboot/uboot-tarball.sha256` | 源码包 SHA256 |
| `logs/02-uboot/02-sd-image.log` | 1GB 镜像创建、三分区、格式化、blkid |
| `logs/02-uboot/03-uboot-defconfig.log` | defconfig 与默认 env 符号 |
| `logs/02-uboot/04-uboot-env-config.log` | 环境变量改存 FAT 的配置改动 |
| `logs/02-uboot/05-uboot-build.log` | 编译完整输出（BUILD_RC=0） |
| `logs/02-uboot/06-uboot-artifacts.log` | 产物、版本串、内建命令、bdinfo 相关 |
| `logs/02-uboot/07-qemu-saveenv-session1.log` | 首次启动 + saveenv + reset 后校验 + bdinfo |
| `logs/02-uboot/08-qemu-saveenv-session2.log` | 新进程再次加载 FAT 环境（跨进程持久化） |
| `logs/02-uboot/09-tap-probe.log` | TAP/bridge/iptables 能力探测 |
| `logs/02-uboot/10-tap-setup.log` | br0/tap0/NAT 建立与 tftpd 监听确认 |
| `logs/02-uboot/11-qemu-tap-tftp.log` | TAP 下 ping 与 TFTP 下载 + md.b 校验 |
| `logs/02-uboot/12-env-image-evidence.log` | 主机侧读取镜像内 uboot.env 与分区表 |
| `logs/02-uboot/13-network-scripts.log` | 网络辅助脚本落盘与当前状态 |

产物目录：`images/sd.img`（1GB，三FAT16+ext4+ext4 分区）、`images/u-boot-vexpress-v2023.01`、`images/{qemu-myifup,wsl-net-up.sh,wsl-net-down.sh}`。

## 7. 结论

- U-Boot v2023.01 已按手册在 `vexpress_ca9x4` 配置下交叉编译成功，环境变量存储已从 FLASH 切换到 FAT（`mmc 0:1` / `uboot.env`）。
- 1 GB SD 镜像已按手册建立三分区布局并完成格式化，QEMU 中被 U-Boot 正确识别。
- `saveenv` 持久化在 reset 后与新进程重启后均成立，且环境内容已在镜像 FAT 分区内直接可见。
- TAP 网络方案可行，`ping` 与 TFTP 下载（79 字节，内容逐字节校验一致）均通过；WSL2 特有约束已记录并给出脚本与备选方案。
