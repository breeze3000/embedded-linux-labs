# 实验日志索引

按仓库编号列出每个实验的日志文件与关键证据。所有日志均为实际执行的原始输出（已脱敏）。

---

## 01-toolchain — 交叉工具链（Bootlin 手册实验 2 / 讲义第 7 章）

摘要：`00-summary.md`

| 日志 | 内容 |
|---|---|
| `01-bootstrap-build.log` | crosstool-NG 1.29.0 bootstrap / configure / make |
| `01-ctng-config-snapshot.config` | `.config` 快照（三元组、musl、GCC 16.2.0、内核头版本） |
| `02-build.log` | 首次 `ct-ng build` 全过程（约 3.2 MB，仓库内最大日志） |
| `03-build.log` | 复跑构建 |
| `04-verify.log` | `arm-linux-gcc --version`、`file` 验证 |
| `05-hello-verify.log` | `qemu-arm -L <sysroot> ./hello` 运行结果 |
| `06-final-config.txt` | 最终工具链配置清单 |
| `07-verify-rerun.log` | 验证复跑 |

关键证据：构建耗时 34m45s、退出码 0；`hello` 为 ARM EABI5、解释器
`/lib/ld-musl-armhf.so.1`，`qemu-arm` 运行返回 0。

---

## 02-uboot — U-Boot 与网络（实验 3 / 讲义第 8、10、11 章）

摘要：`00-summary.md`

| 日志 | 内容 |
|---|---|
| `01-uboot-clone.log`、`01-uboot-source.log`、`01-uboot-source-download.log` | 源码获取的三条路径尝试，含网络受限时的替代方案 |
| `02-sd-image.log` | `cfdisk` 分区、`mkfs.vfat`、disk identifier |
| `03-uboot-defconfig.log`、`04-uboot-env-config.log` | `vexpress_ca9x4_defconfig` 与 `CONFIG_ENV_IS_IN_FAT` 调整 |
| `05-uboot-build.log`、`06-uboot-artifacts.log` | 编译与产物清单 |
| `07-qemu-saveenv-session1.log`、`08-qemu-saveenv-session2.log` | `setenv` 到 `printenv` 的持久化验证（两次会话） |
| `09-tap-probe.log`、`10-tap-setup.log` | WSL2 下 TAP 桥接探测与创建 |
| `11-qemu-tap-tftp.log` | `ping`、`tftp 0x61000000`、`md` 内容校验 |
| `12-env-image-evidence.log` | 环境文件落在 FAT 分区的二进制证据 |
| `13-network-scripts.log` | 网络辅助脚本执行记录 |
| `uboot-tarball.sha256` | 源码包校验 |

---

## 03-kernel — 内核源码与交叉编译（实验 4、5 / 讲义第 12 章）

摘要：`00-summary.md`

| 日志 | 内容 |
|---|---|
| `01-source-probe.log` | 源码渠道探测（github 不可达、git.kernel.org 速率实测） |
| `02-fetch-source.log` | `linux-6.1.y` 获取过程 |
| `03-kernel-config.log` | `vexpress_defconfig` 与 `menuconfig` 关键项（关闭 GCC_PLUGINS、开启 DEVTMPFS_MOUNT） |
| `04-kernel-build.log` | `make -j zImage dtbs` |
| `05-artifacts.log` | `zImage`、`vexpress-v2p-ca9.dtb` 大小与校验 |
| `06-tftp-deploy.log` | TFTP 部署到目标 |
| `07-uboot-bootz-session.log` | `bootz` 启动与预期 panic（此时尚无 rootfs） |
| `08-qemu-cleanup.log` | QEMU 进程清理核对 |

---

## 04-busybox-nfs — BusyBox 最小系统与 NFS 根（实验 6 / 讲义第 13、14 章）

摘要：`08-summary.md`

| 日志 | 内容 |
|---|---|
| `01-probe.log`、`02-fetch-busybox.log` | 环境探测与 BusyBox 1.38 获取 |
| `03-build-static.make.log`、`04-install.log` | 静态构建与 `make install` 到 nfsroot |
| `05-rootfs-skeleton.log` | `/proc`、`/sys`、`/dev`、`inittab`、`rcS` 搭建 |
| `06-nfs-export.log` | `/etc/exports` 与 `exportfs -r` |
| `07-nfs-boot-session.log` | NFS 根启动全过程：`devtmpfs -2`、`No working init found` 及修复后进入 shell |
| `09-rootfs-tree.txt` | rootfs 目录树 |
| `busybox-1.38.0-static.config` | 实际使用的 BusyBox 配置 |

---

## 05-devices-blockfs — 设备访问与块文件系统（实验 7、8 / 讲义第 15、17、19 章）

索引：`00-INDEX.md`；摘要：`10-lab7-summary.md`、`11-lab8-summary.md`；
对比笔记：`12-nfs-vs-block-root.md`

| 日志 | 内容 |
|---|---|
| `01-precheck.log` | 资源与镜像独占检查 |
| `02-lab7-device-exploration.log` | `/dev` 节点、`/sys/class/net`、`/sys/bus/mmc`、thermal |
| `03-lab7-device-tree-detail.log` | mmci / lan9118 / pl011 设备树节点与 uevent |
| `04-lab8-prepare.log`、`05-lab8-sdrootfs.log`、`06-lab8-images.log` | sdrootfs 构建、SquashFS 制作、p2 写入、p3 ext4 格式化 |
| `07-lab8-sd-boot-session.log` | SD 卡离线启动（内核与 DTB 从 FAT 分区 `fatload`） |
| `08-lab8-sd-reboot-persistence.log` | 重启后挂载关系一致性 |
| `09-lab8-data-persistence.log` | `/data` 数据持久化验证 |
| `01-run.out`、`03-run.out`、`07-run.out`、`08-run.out`、`09-run.out` | 对应驱动脚本的会话输出摘要 |

---

## 06-libs — 第三方库交叉编译（实验 9 / 讲义第 21 章）

摘要：`13-lab9-summary.md`；机制笔记：`14-ldso-musl-vs-glibc.md`

| 日志 | 内容 |
|---|---|
| `01-probe.log`、`02-inherit.log`、`03-fetch.log` | 环境探测、上一实验产物继承、zlib 1.3.1 获取 |
| `04-build.log` | Autotools 交叉编译（`--host=`、`DESTDIR` 的 staging/target 分离） |
| `05-demo.log` | `zlib-demo.c` 编译与运行 |
| `06-deploy.log` 至 `10-target-verify-round2.log` | 部署到 SD 根与目标机验证 |
| `11-target-negative-test.log` | 删除 `libz.so.1` 后的加载失败负向测试（验证 musl `ld.so` 行为） |
| `12-wrapup.log` | 收尾核对 |
| `l9-*.sh.txt`（18 个） | 本次实验实际使用的全部构建、部署、QEMU 脚本存档 |
| `zlib-1.3.1.sha256`、`zlib-demo.c`、`zlib.h` | 校验值与源码 |

---

## 07-buildroot — Buildroot 全系统（实验 10 / 讲义第 22 章）

摘要：`14-lab10-summary.md`

| 日志 | 内容 |
|---|---|
| `01-probe.log` 至 `03-fetch-buildroot.log` | 环境探测、可用版本、源码获取（校验见 `03-tarball-sha256.txt`） |
| `05-gcc-check-patch.log` | host GCC 版本检查补丁（`patches/0001-allow-newer-gcc.patch`） |
| `06-defconfig.log` | 外部自定义 musl 工具链、vexpress 内核、包选择 |
| `10-build.log` | 完整构建过程（约 966 KB） |
| `08-artifacts.txt`、`10-images-partial.txt` | `output/` 各目录与镜像清单 |
| `09-sd-image.log`、`10-uboot-env.log` | 写入 SD 镜像与 U-Boot 环境调整 |
| `11-qemu-boot-console.log` | Buildroot 系统启动到 shell |
| `12-qemu-net-console.log`、`13-qemu-net-live.log` | 网络与 `speaker-test`、`alsamixer`、`mpd` 验证 |
| `build.rc`、`dl-status.txt`、`dl-busybox-status.txt` | 构建退出码与下载状态 |

---

## 08-app-debug — 应用开发与远程调试（实验 11、12 / 讲义第 25、26、27 章）

摘要：`00-summary.md`

| 日志 | 内容 |
|---|---|
| `01-probe.log`、`02-probe2.log`、`03-probe3.log` | 工具链、Buildroot host 工具、gdb 可用性探测 |
| `10-lab11-build.log` | `app`（5,416 B）与 `app-dbg`（45,776 B）构建 |
| `11-lab11-image.log` | SquashFS 根镜像重建（1,626,112 B） |
| `12-gdbserver-build.log` | gdbserver 14.2 静态编译，strip 后 629,304 B |
| `13-gdbserver-deploy.log` | 部署到目标机 `/usr/bin/gdbserver` |
| `14-lab12-image.log` | 调试镜像重建 |
| `15-lab12-net-probe.log` | slirp 网络与端口转发探测 |
| `20-lab11-qemu.log` | 目标机运行 `app --demo`（退出码 0） |
| `20-lab12-session.log` | 调试会话驱动记录（`GDB_EXIT_CODE=0`） |
| `21-lab12-target-serial.log` | 目标机串口全量输出（gdbserver 启动、监听端口） |
| `22-lab12-gdb-session.log` | 主机 gdb 完整会话：断点 `main` / `move_player`、`info locals`、`bt` |

关键证据：断点命中，`nx=4, ny=2, hit=0`，栈回溯
`move_player -> run_demo -> main`，`GDB_EXIT_CODE=0`。

---

## 仓库根与 `logs/` 顶层

| 文件 | 内容 |
|---|---|
| `logs/00-env.log` | 环境总览（发行版、内核、工具版本） |
| `logs/00-p0-install.log` | 依赖包安装 |
| `logs/00-apt-mirror-setup.log` | APT 源配置 |