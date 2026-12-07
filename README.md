# Embedded Linux Labs — Bootlin 课程实验实录（QEMU ARM vexpress-a9）

在 WSL2 / Ubuntu 22.04 上用 QEMU 模拟 ARM Versatile Express（Cortex-A9）板卡，
从零走完 Bootlin《Embedded Linux system development》课程的完整链路：
**自建交叉工具链 → U-Boot → 内核 → BusyBox/NFS 根文件系统 → SD 卡块文件系统 →
第三方库 → Buildroot → 应用开发与远程调试**。

每个实验都保留了三样东西：可复现的脚本、完整的执行日志、以及结论性总结。

- 课程材料：Bootlin, *Embedded Linux system development*（CC BY-SA 3.0），
  见 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)。材料本体不入库，只引用链接。
- 许可：脚本与文档 MIT；`logs/` 作为课程材料的衍生作品以 CC BY-SA 3.0 共享。
  见 [LICENSE](LICENSE)。

---

## 目录结构

```
.
├── README.md                 本文件：总览、环境、复现步骤、实验索引
├── LICENSE                   MIT（脚本/文档）+ CC BY-SA 3.0（logs 衍生内容）
├── THIRD-PARTY-NOTICES.md    课程材料署名、组件版本与许可
├── .gitignore                排除 build/downloads/x-tools/nfsroot/镜像等大目录
├── docs/
│   ├── lab-index.md          每个实验的日志文件索引与关键证据
│   ├── environment.md        脱敏后的构建与运行环境
│   └── sanitization-log.md   发布前的日志脱敏记录（规则、命中数、残留校验）
├── scripts/                  实验脚本（可移植，不硬编码家目录）
│   ├── lab01-toolchain/      hello.c（工具链验证程序）
│   ├── lab05-kernel/         内核交叉编译脚本
│   ├── lab06-08-boot/        QEMU 驱动脚本（Python，串口交互 + 会话日志）
│   ├── lab11-app/            ncurses 应用源码、构建与运行脚本
│   ├── lab12-gdb/            gdbserver 构建、远程调试会话与 gdb 脚本
│   └── qemu-net/             QEMU TAP/TFTP 网络辅助脚本（WSL2 适配）
└── logs/                     按实验编号分目录的原始日志（已脱敏）
    ├── 00-env.log 等         环境准备与前置记录
    ├── 01-toolchain/         Crosstool-NG 构建与验证
    ├── 02-uboot/             U-Boot 构建、环境持久化、TAP/TFTP
    ├── 03-kernel/            内核源码获取、配置、编译、TFTP 启动
    ├── 04-busybox-nfs/       BusyBox 最小系统 + NFS 根
    ├── 05-devices-blockfs/   /dev //sys 探索 + SquashFS/ext4/tmpfs 块文件系统
    ├── 06-libs/              zlib 交叉编译、静态/动态链接、musl ld.so
    ├── 07-buildroot/         Buildroot 2023.02.11 全系统构建
    └── 08-app-debug/         应用开发 + gdbserver 远程调试
```

设计原则：**脚本、日志、文档三者分离**。`scripts/` 只放可复现动作，
`logs/` 只放原始执行证据（不做事后修饰），`docs/` 只放解读与索引。
构建产物（`build/`、`downloads/`、`x-tools/`、`nfsroot/`、`images/*.img` 等）
全部由 `.gitignore` 排除，仓库只保存文本与脚本。

---

## 环境要求

| 项 | 版本 / 说明 |
|---|---|
| 宿主 | WSL2，Ubuntu 22.04 LTS (x86_64)，内核 6.18.33.2-microsoft-standard-WSL2 |
| 模拟器 | QEMU 6.2.0（`qemu-system-arm`，`-M vexpress-a9`，128 MiB DRAM） |
| 目标架构 | ARMv7 Cortex-A9，EABIhf，VFPv3-D16 + NEON |
| 交叉工具链 | crosstool-NG 自建 `arm-training-linux-musleabihf`：GCC 16.2.0、binutils 2.47、musl 1.2.6 |
| 主机调试器 | gdb-multiarch 12.1；目标侧 gdbserver 14.2（静态编译） |
| 依赖包 | `build-essential` `bc` `flex` `bison` `libncurses-dev` `libssl-dev` `nfs-kernel-server` `tftpd-hpa` `squashfs-tools` `parted`/`fdisk` `python3` |

工作区约定：脚本默认以**仓库根目录**为 `BASE`，并可通过同名环境变量覆盖；
工具链目录默认 `$HOME/x-tools/arm-training-linux-musleabihf`，可用 `TOOLCHAIN` 覆盖。
因此仓库可以放在任意路径下复现，无需改脚本。

```bash
# 目录布局（脚本自动推导，也可显式指定）
export BASE="$PWD"
export TOOLCHAIN="$HOME/x-tools/arm-training-linux-musleabihf"
```

---

## 实验总览

仓库编号 ↔ Bootlin 手册实验 ↔ 讲义章节的对应关系：

| 仓库目录 | 主题 | 手册实验 | 讲义章节 | 脚本 |
|---|---|---|---|---|
| `01-toolchain` | 用 Crosstool-NG 建 musl 交叉工具链，`qemu-arm` 运行级验证 | 实验 2 | 第 7 章 | `scripts/lab01-toolchain/hello.c` |
| `02-uboot` | U-Boot v2023.01 构建、FAT 环境持久化、TAP/TFTP 通信、SD 镜像分区 | 实验 3 | 第 8、10、11 章 | `scripts/qemu-net/*` |
| `03-kernel` | 内核源码获取（linux-6.1.y → 6.1.193）、`vexpress_defconfig`、交叉编译、TFTP + `bootz` | 实验 4、5 | 第 12 章 | `scripts/lab05-kernel/build-kernel.sh`、`scripts/lab06-08-boot/lab5_boot.py` |
| `04-busybox-nfs` | BusyBox 1.38.0 静态/动态构建、最小 rootfs、NFSv3 根启动、init/inittab、httpd | 实验 6 | 第 13、14 章 | `scripts/lab06-08-boot/lab6_boot.py` |
| `05-devices-blockfs` | `/dev` 与 `/sys` 探索、设备树属性定位；SquashFS 只读根 + ext4 数据区 + tmpfs，纯离线 SD 启动 | 实验 7、8 | 第 15、17、19 章 | `scripts/lab06-08-boot/lab7*_boot.py`、`lab8*_boot.py` |
| `06-libs` | zlib 1.3.1 交叉编译（Autotools）、staging/target 分离、静态与动态链接、musl `ld.so` 机制与负向测试 | 实验 9 | 第 21 章 | 日志内 `l9-*.sh.txt` 存档 |
| `07-buildroot` | Buildroot 2023.02.11 外部 musl 工具链、vexpress 内核 + DTB、alsa/mpd、依赖图 | 实验 10 | 第 22 章 | `logs/07-buildroot/patches/` |
| `08-app-debug` | ncurses 应用交叉编译、gdbserver + 主机 gdb 远程调试（断点/单步/变量/栈回溯） | 实验 11、12 | 第 25、26、27 章 | `scripts/lab11-app/*`、`scripts/lab12-gdb/*` |

递进逻辑与课程一致：先"手工把每一层做一遍"暴露细节与坑，
再用 Buildroot 一次性自动化，最后落到应用开发与调试。
逐实验的日志文件清单与关键证据见 [docs/lab-index.md](docs/lab-index.md)。

---

## 复现步骤

> 以下命令均在 WSL2 Ubuntu 22.04 中执行，`$BASE` 为仓库根目录。
> 完整日志请对照 `logs/` 下同名实验目录。

**1. 环境准备**

```bash
sudo apt update
sudo apt install -y build-essential bc flex bison libncurses-dev libssl-dev \
                    qemu-system-arm nfs-kernel-server tftpd-hpa squashfs-tools \
                    gdb-multiarch python3
```

**2. 交叉工具链（实验 1–2，日志 `logs/01-toolchain/`）**

```bash
git clone https://github.com/crosstool-ng/crosstool-ng
cd crosstool-ng && git checkout crosstool-ng-1.29.0
./bootstrap && ./configure --enable-local && make
./ct-ng arm-cortexa9-linux-gnueabihf   # 载入近似 sample 后按下列项调整
./ct-ng menuconfig
#   TARGET_VENDOR=training, TARGET_ALIAS=arm-linux
#   内核头文件版本不新于目标内核（选 6.1 之前最接近版本）
#   C 库 musl，GCC 16.2.0，启用 C++，清空 Debug facilities
./ct-ng build       # 安装到 $HOME/x-tools/arm-training-linux-musleabihf
```

验证（用仓库内程序）：

```bash
arm-linux-gcc -o hello scripts/lab01-toolchain/hello.c
qemu-arm -L "$TOOLCHAIN/arm-training-linux-musleabihf/sysroot" ./hello
# 若报缺 ld-musl-armhf.so.1，说明需要 -L 指定 sysroot
```

**3. U-Boot + 网络（实验 3，日志 `logs/02-uboot/`）**

```bash
git clone https://source.denx.de/u-boot/u-boot && cd u-boot
git checkout v2023.01
make vexpress_ca9x4_defconfig
export CROSS_COMPILE=arm-linux-
# menuconfig：关闭 CONFIG_ENV_IS_IN_FLASH，开启 CONFIG_ENV_IS_IN_FAT（mmc 0:1）
make -j"$(nproc)"
qemu-system-arm -M vexpress-a9 -m 128M -nographic -kernel u-boot   # Ctrl-a x 退出
```

TAP/TFTP 通信在 WSL2 下需要预先建桥（QEMU 以普通用户启动）：

```bash
sudo bash scripts/qemu-net/wsl-net-up.sh      # br0 192.168.0.1/24 + tap0 + NAT
# 目标侧：setenv ipaddr 192.168.0.100 ; setenv serverip 192.168.0.1 ; ping
# TFTP：tftp 0x61000000 textfile.txt ; md 0x61000000
sudo bash scripts/qemu-net/wsl-net-down.sh
```

**4. 内核（实验 4–5，日志 `logs/03-kernel/`）**

```bash
bash scripts/lab05-kernel/build-kernel.sh     # vexpress_defconfig + zImage + dtbs
python3 scripts/lab06-08-boot/lab5_boot.py    # TFTP 载入 + bootz（此处预期 panic：无 rootfs）
```

**5. BusyBox 最小系统 + NFS 根（实验 6，日志 `logs/04-busybox-nfs/`）**

```bash
git clone https://git.busybox.net/busybox && cd busybox && git checkout 1_38_stable
cp "$BASE/logs/04-busybox-nfs/busybox-1.38.0-static.config" .config
make oldconfig && make -j"$(nproc)" && make CONFIG_PREFIX="$BASE/nfsroot" install
# /etc/exports: 192.168.0.100(rw,no_root_squash,no_subtree_check)  （IP 与括号间不能有空格）
python3 scripts/lab06-08-boot/lab6_boot.py
```

**6. 设备探索与块文件系统（实验 7–8，日志 `logs/05-devices-blockfs/`）**

```bash
python3 scripts/lab06-08-boot/lab7_boot.py
python3 scripts/lab06-08-boot/lab8_boot.py     # SquashFS 根 + ext4 数据区 + tmpfs
```

**7. 第三方库（实验 9，日志 `logs/06-libs/`）**

zlib 1.3.1 走 Autotools，注意 `--host=` 与 `DESTDIR` 的 staging/target 分离：
构建脚本全文存档于 `logs/06-libs/l9-*.sh.txt`。

**8. Buildroot（实验 10，日志 `logs/07-buildroot/`）**

```bash
git clone https://gitlab.com/buildroot.org/buildroot.git
cd buildroot && git checkout 2023.02.x
# 外部自定义 musl 工具链指向 $TOOLCHAIN；内核 vexpress_defconfig + vexpress-v2p-ca9.dtb
# 包：busybox、alsa-utils、mpd、mpd-mpc；输出 rootfs tar
make -j"$(nproc)"          # 注意 0001-allow-newer-gcc.patch 才允许新版 host GCC
```

**9. 应用开发与远程调试（实验 11–12，日志 `logs/08-app-debug/`）**

```bash
bash scripts/lab11-app/build-app.sh     # ncurses app → SD 根文件系统镜像
bash scripts/lab11-app/run-lab11.sh     # 目标机运行 --demo
bash scripts/lab12-gdb/build-gdbserver.sh
bash scripts/lab12-gdb/run-lab12.sh     # QEMU hostfwd 127.0.0.1:12345 → guest:2345
```

`scripts/lab12-gdb/lab12.gdb` 使用 `@APP_DBG@` / `@SYSROOT@` 占位符，
由 `run-lab12.sh` 在运行时替换成本机路径，因此仓库中不保存任何绝对路径。

---

## 已实现的关键结论（摘要）

- **工具链**：musl + EABIhf 工具链产出的 `hello` 为 ARM EABI5，解释器 `/lib/ld-musl-armhf.so.1`，
  `qemu-arm -L <sysroot>` 运行返回 0；静态变体同样通过。
- **U-Boot**：`CONFIG_ENV_IS_IN_FAT` 下 `setenv` → `saveenv` → `reset` → `printenv` 可持久化；
  TAP 网络上 `ping 192.168.0.1` 通，`tftp` 下载到 `0x61000000` 后用 `md` 校验内容。
- **内核**：linux-6.1.193 `vexpress_defconfig`，首次 `bootz` 按预期 panic（无 rootfs），
  证明引导链路正确。
- **BusyBox/NFS**：静态 → 动态切换过程中复现"缺 `ld-musl-armhf.so.1`"，
  补 sysroot 库后正常；`inittab` 控制台改为 `ttyAMA0` 后作业控制无 `can't access tty` 警告。
- **块文件系统**：SquashFS 只读根（`rootwait ro`）+ ext4 `/data` + `/var/log` tmpfs，
  内核与 DTB 从 FAT 分区 `fatload`，实现完全脱离网络的 SD 卡启动，且重启后数据分区内容保留。
- **zlib**：同一份源码同时产出静态库与动态库，通过 `ldd` 与负向测试（删除 `libz.so.1`）
  验证 musl 动态加载器行为。
- **Buildroot**：外部工具链 + vexpress 内核 + mpd/alsa 的完整系统跑通；
  依赖图显示引入 mpd 会把 host 侧 Meson/Python3 拉进构建。
- **远程调试**：gdbserver 静态 629,304 B（strip 后），主机 gdb 完成
  `break main` → `break move_player` → 单步 → `bt`（`move_player → run_demo → main`），
  `GDB_EXIT_CODE=0`。

---

## 已知限制

- QEMU 平台无真实 flash 与外设：U-Boot 环境变量必须存 FAT；实验 7 的硬件探索范围受限。
- Ubuntu 22.04 下 QEMU 播放 `speaker-test` 无声音属已知问题，只判断命令无报错。
- musl 工具链下 gdb/ltrace 功能不完整，实验 12 的完整调试需切到 glibc 工具链（Buildroot 内可选 Bootlin glibc 预编译工具链）。
- 网络受限环境需替换内核/Buildroot 源码获取渠道（日志中记录了 github 不可达时的替代路径）。

## 日志脱敏说明

公开前对 `logs/` 做了统一脱敏：用户名、家目录、Windows 路径、主机名、
MAC、文件系统 UUID、磁盘标识全部替换为中性占位符，命令与输出语义不变。
规则、命中数与残留校验结果见 [docs/sanitization-log.md](docs/sanitization-log.md)。

## 致谢

课程材料由 [Bootlin](https://bootlin.com/training/embedded-linux/) 以 CC BY-SA 3.0 发布，
本仓库的实验设计、日志结构均以其为基准。