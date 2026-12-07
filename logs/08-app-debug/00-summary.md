# 实验 11 / 实验 12：应用开发与远程调试（QEMU Versatile Express A9）

日期：2026-12-06
平台：WSL2 / Ubuntu 22.04.5，Linux 6.18.33.2-2，QEMU 6.2.0，目标机内核 6.1.193+
工具链：/home/user/x-tools/arm-training-linux-musleabihf（crosstool-NG 自建，GCC 16.2.0，musl 1.2.6，hard-float，Cortex-A9）
宿主机调试器：gdb-multiarch 12.1（Ubuntu 12.1-0ubuntu1~22.04.2）
目标机调试桩：gdbserver 14.2（源码 GDB 14.2 自编译，静态链接、strip 后 629,304 B）

## 1. 复用与新增的产物

| 项目 | 路径 | 大小 | sha256 |
|---|---|---|---|
| 应用源码 | build/lab11/app.c | 4,827 B | 232681ec1b7ebacfed72d4cd5a1cf35652469fd711942eb61f6e782ab7c53a46 |
| 发布版（strip，装入只读根） | build/lab11/app | 5,416 B | f2a98e46c114533fa00b6e86995ea635af3cbef85e5c16ca2d354ae243d94ecd |
| 调试版（-O0 -g3，放数据区） | build/lab11/app-dbg | 45,776 B | 85586664b6a2f8aa6701c61e76c1265cef84122ba97578353902193944db860b |
| 只读根镜像 | images/rootfs.squashfs | 1,626,112 B | cce93a32c72f3de5dd5f7c88ee1b60eb764dad656e3d4b98aff528317b1ac08e |
| 目标机 gdbserver | build/sdrootfs/usr/bin/gdbserver | 629,304 B | a9040fddb2e5f12815be87ef8c0b526047aa865f3166ad26314fbc29c02ae188 |
| SD 镜像 | images/sd.img | 1 GiB | p1 FAT16 boot / p2 8 MiB SquashFS root / p3 ~951 MiB ext4 data |

程序零外部依赖（termios + ANSI 转义），因此不依赖 ncurses：目标侧 musl sysroot 与 Buildroot staging/target 中都没有 ncurses 头与库，讲义中的 ncurses 版本无法在本环境链接，故用等价的方向键小游戏代替，保留同样的"交叉编译 + pkg-config 式依赖求解"教学点（本程序无第三方依赖，故命令简化为纯 gcc）。

## 2. 实验 11 应用开发

步骤：
1. 交叉编译两份产物：-O0 -g3 的 app-dbg（主机与数据区保留符号）与 -Os 的 app，后者 arm-linux-strip --strip-unneeded。
2. 用安装到 sdrootfs/usr/bin/app，重建 rootfs.squashfs（1,626,112 B，< p2 8 MiB）并 dd 到 sd.img 第 133120 扇区。
3. 把 app-dbg 与 app.c 放入可写 ext4 数据分区 /data/lab11 —— 体现"只读 SquashFS 根 + 可写 ext4 数据区"的配合：运行时真正被加载的是只读根里的 strip 版，调试符号版放在可写区供 gdbserver 使用，重启不丢失。
4. QEMU 从 sd.img 启动到 shell，验证并运行程序。

目标机证据（logs/08-app-debug/20-lab11-qemu.log）：
```
VFS: Mounted root (squashfs filesystem) readonly on device 179:2.
rcS: root filesystem is read-only SquashFS, setting up writable areas
EXT4-fs (mmcblk0p3): mounted filesystem with ordered data mode.
rcS: /data mounted from /dev/mmcblk0p3 (ext4)
Linux vexpress 6.1.193+ #1 SMP ... armv7l GNU/Linux
/dev/root / squashfs ro,relatime,errors=continue 0 0
/dev/mmcblk0p3 /data ext4 rw,noatime 0 0
-rwxr-xr-x 1 root root 5416 /usr/bin/app
/usr/bin/app --demo ; APP_EXIT=0
demo done: score=1 steps=8
```
即：程序从只读 SquashFS 根运行、加载器解析 musl 动态库成功、退出码 0。

## 3. 实验 12 远程调试

链路：QEMU user-mode 网络（slirp 10.0.2.0/24）+ hostfwd，`-netdev user,id=net0,hostfwd=tcp:127.0.0.1:12345-:2345 -net nic,model=lan9118,netdev=net0`。
目标机 eth0 配 10.0.2.15/24，网关 10.0.2.2 ping 通。目标机执行 `gdbserver 10.0.2.15:2345 /data/lab11/app-dbg --demo`，宿主机 `gdb-multiarch -batch -x labs/lab12/lab12.gdb` 连接 127.0.0.1:12345。

会话要点（logs/08-app-debug/22-lab12-gdb-session.log）：
- 连接后停在 musl 的 _dlstart（0x76fc3cb0），set sysroot 指向工具链 sysroot 后符号解析正常。
- 断点 1 main（app.c:217）命中：argc=2，argv[0]="/data/lab11/app-dbg"，argv[1]="--demo"。
- 断点 2 move_player（app.c:102）命中：主体结构体 g = {px=4, py=2, tx=6, ty=3, score=0, steps=0, quit=0}，dir=82（'R'）。
- 单步两次进入 switch 体（app.c:105 起）：nx=4、ny=2、hit=0，g->steps=0。
- 栈回溯：move_player → run_demo（app.c:205）→ main（app.c:218）。
- 继续至下一次 move_player 命中，score=0、steps=1，观察计步增长。
- 删除断点后 continue，目标机输出 demo 完整按键序列并在 "Child exited with status 0" 结束。
- gdb 进程退出码 GDB_EXIT_CODE=0。

gdbserver 侧（logs/08-app-debug/21-lab12-target-serial.log）：
```
Process /data/lab11/app-dbg created; pid = 86
Listening on port 2345
Remote debugging from host 10.0.2.2, port 46618
demo done: score=1 steps=8
Child exited with status 0
```

## 4. 环境差异与踩到的坑（与讲义不一致处及原因）

1. **ncurses 缺失**：musl sysroot 与 Buildroot output/{staging,target} 均无 ncurses，讲义 `pkg-config --libs --cflags ncurses` 无解，改用零依赖程序；pkg-config 交叉用法已在实验 9（zlib/ipcalc）中覆盖。
2. **musl 下 gdbserver 无法解析空主机名**：`gdbserver :2345 ...` 报 `cannot resolve name: Try again`（无 /etc/resolv.conf，musl getaddrinfo 对空节点的处理与 glibc 不同），实证解决方式是显式绑定 `10.0.2.15:2345`。
3. **gdbserver 必须静态链接**：动态构建依赖 libstdc++.so.6 / libgcc_s.so.1，目标 rootfs 只有 musl libc，运行时无法启动；改为 `LDFLAGS=-static` 重编，strip 后 629,304 B（讲义提到"目标机只需约 300 KB"，量级一致）。
4. **QEMU 6.2 中 lan9118 不是可插拔设备**：`-device lan9118` 报 `Parameter 'driver' expects a pluggable device type`，必须用 `-net nic,model=lan9118,netdev=net0` 的旧式语法绑定板载 SMSC911x 控制器；目标机 dmesg 显示 `smsc911x 4e000000.ethernet eth0` 确认驱动匹配。
5. **hostfwd 需要 guest 显式配 IP**：rcS 不做 DHCP，需手动 ifconfig；未配 IP 时 gdb 连接表现为 Connection reset by peer。
6. 讲义以 strace/ltrace 作为调试前置步骤；本轮目标明确限定断点/单步/变量/栈回溯，未安装 ltrace，strace 未纳入本实验日志（已在实验 9 目标包中讨论）。

## 5. 可复现脚本

| 脚本 | 作用 |
|---|---|
| labs/lab11/build-app.sh | 编译 app/app-dbg、strip、装入 sdrootfs、重建 SquashFS、写 sd.img p2、把调试产物放入 p3 /data/lab11 |
| labs/lab11/run-lab11.sh | 启动 QEMU，验证挂载类型（squashfs ro + ext4 rw）并运行 /usr/bin/app --demo |
| labs/lab12/build-gdbserver.sh | 用 ARM musl 工具链静态交叉编译 GDB 14.2 的 gdbserver，strip 后装入 sdrootfs/usr/bin |
| labs/lab12/run-lab12.sh | 带 hostfwd 启动 QEMU、配目标机网络、启动 gdbserver、在宿主机执行 gdb 会话并记录退出码 |
| labs/lab12/lab12.gdb | gdb 批处理脚本（set sysroot、target remote、断点、单步、变量、bt） |

日志目录：/home/user/embedded-linux-labs/logs/08-app-debug/
- 01-probe.log、02-probe2.log、03-probe3.log：环境探测（无残留 QEMU、工具链、gdb 源码、apt 安装）
- 10-lab11-build.log、11-lab11-image.log：实验 11 编译与镜像
- 20-lab11-qemu.log：实验 11 目标机运行
- 12-gdbserver-build.log、13-gdbserver-deploy.log、14-lab12-image.log：实验 12 调试桩构建与镜像
- 20-lab12-session.log、21-lab12-target-serial.log、22-lab12-gdb-session.log：实验 12 远程调试会话