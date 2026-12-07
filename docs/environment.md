# 构建与运行环境（脱敏）

本文件记录实验执行时的实际环境，已按 `docs/sanitization-log.md` 的规则脱敏。
占位符含义：`user` = 本地用户名，`/home/user` = 本地家目录，`wsl-host` = 本地主机名。

## 宿主与虚拟机

| 项 | 值 |
|---|---|
| 宿主系统 | Windows 11 |
| 虚拟机 | WSL2，WSL 版本 2.7.14.0，`systemd=true` |
| 发行版 | Ubuntu 22.04.5 LTS (Jammy)，x86_64 |
| WSL 内核 | 6.18.33.2-microsoft-standard-WSL2 |
| 用户名 / UID | `user` / 1000（系统级操作使用 root） |
| 工作区 | `/home/user/embedded-linux-labs` |

## 目标平台（QEMU）

| 项 | 值 |
|---|---|
| 模拟器 | QEMU 6.2.0（`qemu-system-arm` / `qemu-arm`） |
| 机器 | `-M vexpress-a9`（ARM Versatile Express，Cortex-A9） |
| 内存 | 128 MiB DRAM |
| 串口 | `ttyAMA0`（PL011），`-nographic -serial stdio` |
| 存储 | `images/sd.img`，1 GiB，DOS 分区表（disk identifier 已脱敏为 `0x00000000`） |
| 分区 | p1 64 MiB FAT16（`boot`，内核 + DTB + U-Boot 环境）；p2 SquashFS 只读根；p3 ext4 数据区（`/data`） |

## 交叉工具链

| 项 | 值 |
|---|---|
| 构建器 | crosstool-NG 1.29.0（本地 `--enable-local` 构建） |
| 三元组 | `arm-training-linux-musleabihf` |
| 短别名 | `arm-linux-`（`arm-linux-gcc` 等） |
| GCC | 16.2.0 |
| binutils | 2.47 |
| C 库 | musl 1.2.6 |
| 浮点 / ABI | hard-float，EABIhf，VFPv3-D16 + NEON |
| 安装位置 | `$HOME/x-tools/arm-training-linux-musleabihf` |
| 首次构建耗时 | 34m45s，退出码 0 |

## 构建组件版本

| 组件 | 版本 |
|---|---|
| U-Boot | v2023.01（`vexpress_ca9x4_defconfig`） |
| Linux 内核 | 6.1.193（`linux-6.1.y`，`vexpress_defconfig`） |
| BusyBox | 1.38.0（静态 + 动态两次构建） |
| Buildroot | 2023.02.11（外部自定义 musl 工具链） |
| zlib | 1.3.1 |
| GDB / gdbserver | 14.2（gdbserver 静态编译，strip 后 629,304 B） |
| 主机调试器 | gdb-multiarch 12.1（Ubuntu 12.1-0ubuntu1~22.04.2） |
| ncurses | Buildroot 提供的 6.4 |

## 网络拓扑

两套网络在不同实验中使用：

| 方式 | 主机侧 | 目标侧 | 用途 |
|---|---|---|---|
| TAP 桥接 | `br0` = 192.168.0.1/24，`tap0` 归普通用户 | 192.168.0.100/24 | U-Boot `ping` / TFTP 部署、NFS 根（实验 3 至 8） |
| QEMU user-mode（slirp） | 127.0.0.1:12345 转 guest:2345 | 10.0.2.15，网关 10.0.2.2 | 免 root 的远程调试端口转发（实验 12） |

- TAP 方案需 root 预先创建 `br0`/`tap0` 并配置 NAT（`scripts/qemu-net/wsl-net-up.sh`），
  QEMU 本身以普通用户运行，故使用 `-net tap,ifname=tap0,script=no,downscript=no`。
- NFS 导出行：`192.168.0.100(rw,no_root_squash,no_subtree_check)`，挂载参数
  `root=/dev/nfs nfsroot=192.168.0.1:<nfsroot>,nfsvers=3,tcp rw`。
- 目标机 MAC（QEMU 默认网卡）已脱敏为 `52:54:00:00:00:01`。

## 环境差异导致的已知限制

1. github.com 在实验环境内 DNS 解析到 127.0.0.1，内核与 Buildroot 源码获取改用
   git.kernel.org / gitlab.com / 本地 tar 包，日志 `logs/03-kernel/01-source-probe.log` 有记录。
2. QEMU 在 Ubuntu 22.04 上无声卡输出，`speaker-test` 只校验命令成功。
3. musl 下 gdb/ltrace 不完整，完整远程调试手册建议改用 glibc 工具链；
   本次实验 12 使用自建 musl 工具链 + 静态 gdbserver，并明确记录该差异。