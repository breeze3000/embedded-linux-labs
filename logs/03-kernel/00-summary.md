# 阶段 P3：Linux 内核（Bootlin 实验 4 / 实验 5）

执行时间：2026-12-06
平台：WSL2 Ubuntu 22.04 + QEMU 6.2.0，目标板 vexpress-a9（ARM Versatile Express，Cortex-A9，128 MiB DRAM）

## 一、实验 4：获取内核源码

### 渠道决策
| 渠道 | 结果 |
|---|---|
| github.com（手册原始方案） | DNS 解析到 127.0.0.1，不可用 |
| git.kernel.org（官方 git） | 可连通，但实测约 29 KB/s，浅克隆中途 fatal: early EOF |
| cdn.kernel.org（官方 tarball） | 可连通，约 29 KB/s，136 MB 需约 1.3 小时 |
| mirrors.tuna.tsinghua.edu.cn/kernel（采用） | 约 22–25 MB/s |

### 采用的获取方式
- 下载 linux-6.1.193.tar.xz（stable linux-6.1.y 分支最新快照，与后续实验 6/8 的 6.1.x 内核基线一致）
- 完整性校验：本地 sha256 = e47276bbbc8aa191c5421ff2f6e0da87e25073042bc242e4afb1e53ab4ddcd80
  与 kernel.org 官方 sha256sums.asc 中 linux-6.1.193.tar.xz 条目逐字节一致
- 官方仓库引用记录（实验 4 要求的两条线）：
  - stable refs/heads/linux-6.1.y = 4560fa720c48d7341a248bbd0d722db71ba6b421
  - mainline refs/heads/master（torvalds/linux） = d14d00a5fea1ee2540be6a2238314b7ba1e41f86
- 解压到 $BASE/build/linux，本地 git 初始化：分支 linux-6.1.y，快照 commit 4b8296b8e29ec1596466b5af6b6598606db4f005，标签 v6.1.193
- 源码体积：2.0 GiB；make kernelversion -> 6.1.193

### 配置体系理解（手册第 12 章要点在本机验证）
- 配置语言为 Kconfig：bool / tristate / int / hex / string，依赖 depends on / select
- 板级起点为 arch/arm/configs/vexpress_defconfig，make vexpress_defconfig 生成 .config（约 3900 行）
- 交互调整用 menuconfig；本次为可脚本复现，改用等价的 scripts/config --disable/--enable + make olddefconfig，效果一致且可审计
- 产物分层：vmlinux（ELF，调试用）-> Image（裸二进制）-> zImage（自解压，bootz 的对象）；DTB 由 dtbs 目标生成

## 二、实验 5：交叉编译内核

### 编译环境
- 工具链：/home/user/x-tools/arm-training-linux-musleabihf/bin/arm-linux-gcc，GCC 16.2.0，binutils 2.47（本地 P1 自建；内核编译不使用 musl C 库，仅用编译器）
- 环境变量：ARCH=arm、CROSS_COMPILE=arm-linux-、PATH 含工具链 bin
- 并行度：nproc = 12

### 配置改动（手册要求项）
| 选项 | 结果 |
|---|---|
| CONFIG_GCC_PLUGINS | 关闭（# CONFIG_GCC_PLUGINS is not set），避免新版 GCC 与插件 ABI 冲突 |
| CONFIG_DEVTMPFS_MOUNT | 开启，实验 6 起 rootfs 需要自动挂载 devtmpfs |
| .config sha256 | 12048f68d08771613e25b5ac1a3bdb213b096f3129d2ac903ef8ebb5b03526dd |

### 编译结果
- 命令：make -j12 zImage dtbs
- 退出码 0，耗时约 7 分钟（16:06:04 -> 16:13:03）

| 产物 | 路径 | 大小 |
|---|---|---|
| zImage | $BASE/build/linux/arch/arm/boot/zImage | 5525688 字节（5.3 MiB） |
| DTB | $BASE/build/linux/arch/arm/boot/dts/vexpress-v2p-ca9.dtb | 14081 字节（16 KiB） |
| 归档副本 | $IMG/zImage-6.1.193-vexpress、$IMG/vexpress-v2p-ca9-6.1.193.dtb、$IMG/vmlinux-6.1.193 | 同上 |

- file 结果：zImage = Linux kernel ARM boot executable zImage (little-endian)；DTB = Device Tree Blob version 17，boot CPU 0
- DTB compatible 链：arm,vexpress,v2p-ca9 -> arm,vexpress,v2m-p1 -> arm,vexpress
- 内核内嵌版本串：Linux version 6.1.193+ (root@wsl-host) (arm-linux-gcc (crosstool-NG UNKNOWN) 16.2.0, GNU ld 2.47) #1 SMP

## 三、启动验证（复用 P2 TAP/TFTP 链路）

### 部署
- /srv/tftp/zImage <- zImage 归档副本
- /srv/tftp/vexpress-v2p-ca9.dtb <- DTB 归档副本
- 网络沿用 P2 的 br0=192.168.0.1/24 + 预创建 tap0（owner user），QEMU 参数：
  -net tap,ifname=tap0,script=no,downscript=no -net nic,model=lan9118
- QEMU 仍挂载 P2 的 sd.img，U-Boot 环境变量（ipaddr/serverip）来自其 FAT 分区

### U-Boot 侧操作序列
    setenv ipaddr 192.168.0.100
    setenv serverip 192.168.0.1
    setenv netmask 255.255.255.0
    setenv bootargs console=ttyAMA0
    tftp 0x61000000 zImage
    tftp 0x62000000 vexpress-v2p-ca9.dtb
    bootz 0x61000000 - 0x62000000

### 关键证据（摘自 07-uboot-bootz-session.log）
| 环节 | 证据 |
|---|---|
| U-Boot | U-Boot 2023.01 (Dec 06 2026 - 15:20:58 +0800)，DRAM: 128 MiB |
| 网卡 | smc911x: detected LAN9118 controller，MAC 52:54:00:00:00:01 |
| TFTP zImage | Filename 'zImage' / Load address: 0x61000000 / 3.9 MiB/s / Bytes transferred = 5525688 (5450b8 hex) |
| TFTP DTB | Filename 'vexpress-v2p-ca9.dtb' / Bytes transferred = 14081 (3701 hex) |
| bootz | Kernel image @ 0x61000000 [ 0x000000 - 0x5450b8 ]；Loading Device Tree to 66b15000, end 66b1b700 ... OK；Starting kernel ... |
| 内核版本 | Linux version 6.1.193+ ... #1 SMP Sun Dec 6 16:12:53 CST 2026 |
| 设备树生效 | OF: fdt: Machine model: V2P-CA9 |
| 内存 | Memory: 99936K/131072K available |
| CPU | smp: Brought up 1 node, 1 CPU |
| 控制台 | printk: console [ttyAMA0] enabled |
| MMC 识别 | mmcblk0 及 mmcblk0p1/p2/p3（对应 sd.img 三分区） |
| 结果 | Kernel panic - not syncing: VFS: Unable to mount root fs on unknown-block(0,0) |

### 结论
内核本体、DTB 传递、串口控制台、内存与 MMC 驱动均工作正常。panic 属实验 5 预期结果：bootargs 未提供根文件系统（root= 指向的块设备不存在），内核 prepare_namespace() 挂载失败后按设计 panic。实验 6 提供 BusyBox rootfs（NFS root）后即可进入 shell。

## 四、日志文件索引
| 文件 | 内容 |
|---|---|
| 01-source-probe.log | 磁盘、既有源码、DNS、各渠道可达性探测 |
| 02-fetch-source.log | 远程 ref 记录、镜像下载、sha256 校验、解压与 git 初始化、kernelversion |
| 03-kernel-config.log | defconfig 生成、GCC_PLUGINS/DEVTMPFS_MOUNT 调整、关键选项核对、.config 指纹 |
| 04-kernel-build.log | 完整编译输出与退出码 |
| 05-artifacts.log | 产物大小、file 类型、版本串、DTB compatible |
| 06-tftp-deploy.log | TFTP 目录部署 |
| 07-uboot-bootz-session.log | QEMU 串口完整会话（U-Boot -> TFTP -> bootz -> 内核启动 -> panic） |
| /home/user/embedded-linux-labs/lab/lab5-build-kernel.sh | 可复现编译脚本 |
| /home/user/embedded-linux-labs/lab/lab5_boot.py | QEMU + U-Boot 自动化会话脚本 |

## 五、遗留事项
1. P2 收尾遗留两个 qemu-system-arm 进程（PID 435、447，均挂载 sd.img，各占约 99% CPU），需终止后才能干净复用 sd.img（实验 8 需要）。
2. 手册实验 5 末尾可选项（把 TFTP+bootz 流程写入 bootcmd 实现自动启动）未执行，因需 saveenv 改写 sd.img 内 FAT 环境区；建议在实验 6 完成 rootfs 后一并写入（届时 bootargs 还需带 root=/dev/nfs ...）。
