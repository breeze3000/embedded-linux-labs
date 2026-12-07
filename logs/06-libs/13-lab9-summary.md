# 实验 9：第三方库与应用（zlib 交叉编译 / 静态与动态链接 / SD 根文件系统部署）

- 执行时间：2026-12-06 19:19 ~ 19:57（Asia/Shanghai）
- 环境：WSL2 / Ubuntu-22.04 / QEMU vexpress-a9（Cortex-A9）/ 内核 6.1.193+ / BusyBox v1.38.0（静态）
- 目标机 root：SquashFS 只读根（`/dev/mmcblk0p2`，`rootwait ro`）+ ext4 数据区（`/dev/mmcblk0p3` -> `/data`）
- 内核与 DTB：仍从 FAT 分区 p1 由 U-Boot `fatload` 加载（延续实验 8 的离线 SD 启动链路）

## 1. 工具链与库版本

| 项目 | 实际值 |
|---|---|
| 交叉工具链 | `/home/user/x-tools/arm-training-linux-musleabihf`（crosstool-NG 自建） |
| `arm-linux-gcc -dumpmachine` | `arm-training-linux-musleabihf` |
| GCC / binutils / C 库 | GCC 16.2.0 / binutils 2.47 / musl 1.2.6（hard-float，cortex-a9） |
| 第三方库 | zlib 1.3.1（`ZLIB_VERSION "1.3.1"`，`ZLIB_VERNUM 0x1310`） |
| zlib 源码 | `https://www.zlib.net/fossils/zlib-1.3.1.tar.gz`，1,512,791 B |
| 源码校验 | `9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23`（见 `zlib-1.3.1.sha256`） |

## 2. 编译方式（staging / target 分离）

```
CC=arm-linux-gcc AR=arm-linux-ar RANLIB=arm-linux-ranlib \
CFLAGS="-O2 -fPIC" ./configure --prefix=/usr
make -j$(nproc)
make DESTDIR=$HOME/embedded-linux-labs/build/staging-zlib install
```

- zlib 的 `configure` 默认同时构建静态库与共享库；首次误加 `--static` 会把 `shared` 置 0，只产出 `libz.a`（已记录为失败项，见 §7）。
- 生成的 `LDSHARED` 实际为：`arm-linux-gcc -shared -Wl,-soname,libz.so.1,--version-script,zlib.map`
- `arm-linux-readelf -d libz.so.1.3.1` -> `NEEDED libc.so`，`SONAME libz.so.1`

### staging space（`build/staging-zlib`，仅作编译依赖，不进目标机）

| 路径 | 大小 |
|---|---|
| `usr/include/zlib.h` | 96,829 B |
| `usr/include/zconf.h` | 16,464 B |
| `usr/lib/libz.a`（静态库） | 96,076 B |
| `usr/lib/libz.so.1.3.1`（共享库，未 strip） | 94,812 B |
| `usr/lib/libz.so` -> `libz.so.1.3.1` | 符号链接 |
| `usr/lib/libz.so.1` -> `libz.so.1.3.1` | 符号链接 |
| `usr/lib/pkgconfig/zlib.pc` | 252 B |
| `usr/share/man/man3/zlib.3` | 4,476 B |

### target space（`build/target-lab9`，只放运行时文件）

| 路径 | 大小 | 说明 |
|---|---|---|
| `opt/vendor/lib/libz.so.1.3.1` | 88,396 B | strip --strip-debug 后（原 94,812 B） |
| `opt/vendor/lib/libz.so.1` -> `libz.so.1.3.1` | 13 B | SONAME 符号链接 |
| `usr/bin/zlib-demo-dyn` | 5,404 B | strip --strip-all（原 7,696 B） |
| `usr/bin/zlib-demo-static` | 82,964 B | strip --strip-all（原 104,800 B） |
| `usr/bin/ldd` | 109 B | musl 版 ldd 包装脚本（见 §5） |
| `usr/lib/libc.so` | 825,884 B | musl 运行时（未 strip，作为 loader 实体） |
| `lib/ld-musl-armhf.so.1` -> `../usr/lib/libc.so` | 18 B | 动态加载器 |
| `etc/ld-musl-armhf.path` | 45 B | `/lib:/usr/local/lib:/usr/lib:/opt/vendor/lib` |

校验：target 中不存在 `*.h`、`*.a`、`*.pc` —— staging/target 分离成立。

## 3. 示例程序与两种链接方式

源码 `zlib-demo.c`（已归档）：调用 `zlibVersion()` / `zlibCompileFlags()` / `compress2()` / `uncompress()` / `crc32()`，做一次 round-trip 并校验。

```
# 动态链接
arm-linux-gcc -O2 -Wall -o zlib-demo-dyn zlib-demo.c \
    -I$STAGING/usr/include -L$STAGING/usr/lib -lz
# 静态链接
arm-linux-gcc -O2 -Wall -static -o zlib-demo-static zlib-demo.c \
    -I$STAGING/usr/include -L$STAGING/usr/lib -lz
```

pkg-config 交叉用法（记录）：`PKG_CONFIG_LIBDIR=$STAGING/usr/lib/pkgconfig`，`pkg-config --cflags zlib` 为空，`--libs zlib` 为 `-lz`。

ELF 差异：

| 程序 | 类型 | 动态段 |
|---|---|---|
| `zlib-demo-dyn` | ELF 32-bit LSB executable, ARM, EABI5, dynamically linked, interpreter /lib/ld-musl-armhf.so.1 | `NEEDED libz.so.1`、`NEEDED libc.so` |
| `zlib-demo-static` | ELF 32-bit LSB executable, ARM, EABI5, statically linked | `There is no dynamic section in this file`，interpreter 计数 0，含 25 个 zlib 文本符号 |

## 4. SD 根文件系统集成（重做 p2）

- 同步内容：`libz.so.1.3.1` + `libz.so.1` -> `sdrootfs/opt/vendor/lib/`；两个示例与 `ldd` -> `sdrootfs/usr/bin/`；`ld-musl-armhf.path` -> `sdrootfs/etc/`；`libc.so` 与 loader 符号链接按实验 8 结构补齐。
- 打包：`mksquashfs sdrootfs images/rootfs.squashfs -comp gzip -noappend -all-root`
  - 结果 1,306,624 B（Filesystem size 1273.47 K），p2 分区容量 4 MiB（8192 x 512 B），占用约 31%
  - sha256 `c40991cb642511ac31fa191652300e36854aea7eec0092cf43f75cf08f1e0912`（与写入 p2 后回读一致）
- 写入：`losetup -f --show --partscan images/sd.img` -> `dd if=rootfs.squashfs of=/dev/loopXp2 bs=1M conv=notrunc` -> `sync`
- 校验：p2 首字节 `hsqs`，`blkid /dev/loop0p2` -> `TYPE="squashfs"`；p1 仍为 FAT `LABEL=boot`（`zImage`、`vexpress-v2p-ca9.dtb`、`uboot.env` 未改动）；p3 仍为 `LABEL="data"` ext4。

## 5. 目标机验证证据（QEMU 三次启动，均到 shell）

启动命令：
`qemu-system-arm -M vexpress-a9 -m 128M -display none -serial stdio -drive file=images/sd.img,format=raw,if=sd -kernel build/u-boot/u-boot`

内核侧：`VFS: Mounted root (squashfs filesystem) readonly on device 179:2`；`rcS: /data mounted from /dev/mmcblk0p3 (ext4)`；`root@vexpress:~#`。`/proc/cmdline` = `console=ttyAMA0 root=/dev/mmcblk0p2 rootwait ro`；`/proc/filesystems` 含 `squashfs`、`ext4`、`tmpfs`。

### 5.1 ldd 解析动态库

```
root@vexpress:~# ldd /usr/bin/zlib-demo-dyn
        /lib/ld-musl-armhf.so.1 (0x76f2f000)
        libz.so.1 => /opt/vendor/lib/libz.so.1 (0x76f1a000)
        libc.so => /lib/ld-musl-armhf.so.1 (0x76f2f000)
```

`libz.so.1` 被解析到非默认目录 `/opt/vendor/lib`，证明 `etc/ld-musl-armhf.path` 生效。

`ldd /usr/bin/zlib-demo-static` -> `/lib/ld-musl-armhf.so.1: Not a valid dynamic program`（静态程序无动态段，符合预期）。

### 5.2 静态版本可独立运行（正反双向）

```
/usr/bin/zlib-demo-static                    -> 退出码 0
chroot /data/t /usr/bin/zlib-demo-static     -> 退出码 0（沙箱内无 libz、无 path 文件）
```

### 5.3 动态链接的负向对照（证明库必须在 loader 搜索路径）

| 场景 | 结果 |
|---|---|
| A. chroot 内无 libz、无 path 文件 | `Error loading shared library libz.so.1: No such file or directory (needed by /usr/bin/zlib-demo-dyn)` + 5 条 `symbol not found`，退出码 127 |
| B. 同一 chroot 内运行静态版 | 成功，退出码 0（完全自包含） |
| C. 把 `libz.so.1.3.1` 放进默认目录 `usr/lib` | 动态版成功，退出码 0 |
| D. `LD_LIBRARY_PATH=/data/l2` | `ldd` 显示 `libz.so.1 => /data/l2/libz.so.1`，运行成功（环境变量优先于 path 文件） |

### 5.4 版本与结果一致性（目标机实际输出，动态版与静态版完全一致）

```
zlib version  : 1.3.1
compile flags : 0x00000095
input (57 B)  : Bootlin embedded Linux lab9: zlib static/shared link test
compressed    : 64 B (ratio 110%)
decompressed  : 58 B, round-trip OK
crc32         : 0x550e0f83
```

## 6. ld.so 环节的实际做法

详见 `14-ldso-musl-vs-glibc.md`。结论：本项目工具链是 musl，不存在 glibc 的 `/etc/ld.so.conf` + `/sbin/ldconfig` + `/etc/ld.so.cache` 机制；实际等价物是 `/etc/ld-musl-armhf.path`（纯文本、冒号分隔目录、运行期直接读取、无需生成缓存）。讲义中该环节通过 5.3 的 A/C 对照得到等价验证。

## 7. 失败项与偏差记录

1. zlib 首次只产出静态库：`./configure --shared --static` 中 `--static` 覆盖 `--shared`（configure 内 `-t|--static) shared=0`），Makefile 中 `SHAREDLIB` 等为空。修正：去掉 `--static`，默认即同时构建两者。
2. 下载源 404：`https://zlib.net/zlib-1.3.1.tar.gz` 返回 404，改用官方 `www.zlib.net/fossils/`（前两次 180 s 超时，第三次成功），未使用第三方镜像。
3. demo 脚本语法错误：heredoc 中误留 `echo "static:");`，`bash -n` 定位后删除多余 `);`。
4. 目标机 `ldd` 不存在：BusyBox 该次编译未含 `ldd` applet（`busybox --list` 确认缺失），`/bin/sh: ldd: not found`。修正：在 target 增加 109 B 的 musl 风格 ldd 脚本（`exec /lib/ld-musl-armhf.so.1 --list "$@"`），未重编 BusyBox。
5. 负向测试首次被污染：上一轮在 `/data/t` 残留的 `opt/vendor/lib/libz.so.1.3.1` 与 `etc/ld-musl-armhf.path` 使"无 libz"用例假成功；`rm -rf /data/t` 重测后得到正确失败（退出码 127）。测试残留已清理，`/data` 仅保留 `README.txt`、`lab8-persist.txt`、`logs/`、`upload/`、`lost+found/`。
6. `df -h /` 显示 100%：只读 SquashFS 的大小统计即镜像实际占用（1.3M/1.3M），非告警。可写区为 `/data`（917.7M，已用 2.3M）。
7. 镜像容量：p2 仅 4 MiB，本次镜像 1.3 MiB 可容纳；若后续继续加入库，需要重新规划 p2 大小。

## 8. 产物与日志清单

- 镜像：`/home/user/embedded-linux-labs/images/rootfs.squashfs`、`/home/user/embedded-linux-labs/images/sd.img`
- staging：`/home/user/embedded-linux-labs/build/staging-zlib`
- target：`/home/user/embedded-linux-labs/build/target-lab9`
- rootfs 源目录：`/home/user/embedded-linux-labs/build/sdrootfs`
- 日志（本目录）：`01-probe.log`、`02-inherit.log`、`03-fetch.log`、`04-build.log`、`05-demo.log`、`06-deploy.log`、`07-image.log`、`08-target-verify.log`、`09-ldd-and-image.log`、`10-target-verify-round2.log`、`11-target-negative-test.log`、`12-wrapup.log`、`zlib-1.3.1.sha256`、`zlib-demo.c`、`zlib.h`、`l9-*.sh.txt`（全部执行脚本）
