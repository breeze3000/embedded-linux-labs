# 实验 7 —— 访问硬件设备（Accessing Hardware Devices）

平台：QEMU `vexpress-a9`（ARM Versatile Express, Cortex-A9），内核 Linux 6.1.193，根文件系统 NFS root
（`/dev/nfs`，`192.168.0.1:/home/user/embedded-linux-labs/nfsroot`）。
原始会话日志：`02-lab7-device-exploration.log`、`03-lab7-device-tree-detail.log`。

## 1. 实验目标

交付物要求的三件事：
1. 通过 `/proc/device-tree` 定位 vexpress 上的 `mmci`（PL180）、`smc911x`（lan9118）、`pl011` 等设备节点；
2. 通过 `/sys/class`、`/sys/devices` 找到设备在内核中的对象与真实路径；
3. 用 `dd`、`hexdump` 等对字符设备与块设备做实际读写访问验证。

## 2. /dev 设备与设备号

`/dev` 由内核 `devtmpfs` 自动填充（无需手工 `mknod`）：

| 节点 | 类型 | major,minor | 对应驱动/子系统 |
|---|---|---|---|
| `/dev/console` | 字符 | 5,1 | tty 层控制台 |
| `/dev/tty` | 字符 | 5,0 | 当前控制终端 |
| `/dev/ttyAMA0` | 字符 | 204,64 | AMBA PL011 UART0（`/proc/tty/drivers`：`ttyAMA /dev/ttyAMA 204 64-77 serial`） |
| `/dev/ttyAMA1`~`3` | 字符 | 204,65~67 | PL011 UART1~3 |
| `/dev/null` | 字符 | 1,3 | mem 字符设备 |
| `/dev/zero` | 字符 | 1,5 | mem 字符设备 |
| `/dev/random` `/dev/urandom` | 字符 | 1,8 / 1,9 | 随机数 |
| `/dev/ptmx` + `/dev/ptyp*` `/dev/ttyp*` | 字符 | 5,2 / 2,3 | pty 伪终端 |
| `/dev/mmcblk0` | 块 | 179,0 | mmci-pl18x（PL180）→ SD 卡 |
| `/dev/mmcblk0p1` | 块 | 179,1 | FAT16 boot |
| `/dev/mmcblk0p2` | 块 | 179,2 | 实验 8 的 SquashFS rootfs |
| `/dev/mmcblk0p3` | 块 | 179,3 | ext4 data |
| `/dev/mtdblock0` `/dev/mtdblock1` | 块 | 31,0 / 31,1 | NOR flash（`/dev/mtd0` 32MB、`/dev/mtd1` 8MB） |
| `/dev/gpiochip0..3`、`/dev/rtc0`、`/dev/hwrng`、`/dev/vcs*` | 字符 | — | gpio / rtc / hwrng / vc 子系统 |

`/proc/devices` 中字符设备可见 `mem pty tty /dev/console /dev/ptmx vcs misc input fb mtd alsa ptm pts usb ttyAMA(204) drm rtc gpiochip`，块设备可见 `sd mtdblock mmcblk`。

`/proc/partitions`（1KB 块）：

```
mmcblk0     1048576   (= 1 GiB SD 镜像)
mmcblk0p1     65536   (64 MiB)
mmcblk0p2      8192   (8 MiB)
mmcblk0p3    973824   (951 MiB)
mtdblock0    131072   (64 MiB NOR)
mtdblock1     32768   (16 MiB NOR, 第二片)
```

## 3. 字符设备访问验证

| 操作 | 结果 |
|---|---|
| `echo LAB7_CHARDEV_WRITE_TO_TTYAMA0 > /dev/ttyAMA0` | 字符串直接回显到串口控制台，证明 PIO 写入 PL011 数据寄存器生效 |
| `dd if=/dev/zero of=/dev/null bs=1024 count=200` | `204800 bytes (200.0KB) copied`，零设备 → 空设备链路正常 |
| `dd if=/dev/urandom bs=16 count=1 \| hexdump -C` | 输出 16 字节随机数（如 `52 cf d1 b3 0d 00 38 90 3b 49 e4 e1 5c 17 1f 4c`） |
| `cat /proc/tty/drivers` | `ttyAMA /dev/ttyAMA 204 64-77 serial` |

## 4. 块设备访问验证

```
dd if=/dev/mmcblk0 bs=512 count=1 | hexdump -C     # 读到 MBR
```
- 偏移 `0x1BE` 起三个分区表项：`type=0e`（FAT16 LBA）、`type=83`（Linux）×2；
- 结束标志 `55 aa`。

```
dd if=/dev/mmcblk0p1 bs=512 count=1 | hexdump -C   # 读到 FAT16 引导扇区
```
- `eb 3c 90` + OEM `mkfs.fat`、卷标 `boot`、字符串 `FAT16`。

`/sys/block/mmcblk0/`：`dev=179:0`、`size=2097152`（512B 扇区）、`ro=0`、`removable=0`、
`queue/rotational=0`、`queue/physical_block_size=512`、`queue/scheduler=[mq-deadline] kyber none`。
分区起点/长度：`p1 start=2048 size=131072`、`p2 start=133120 size=16384`、`p3 start=149504 size=1947648`。

## 5. /sys/class 观察

| 路径 | 关键值 |
|---|---|
| `/sys/class/net/eth0/address` | `52:54:00:00:00:01` |
| `/sys/class/net/eth0/speed` | `100` |
| `/sys/class/net/eth0/operstate` | `up` |
| `/sys/class/net/eth0/statistics` | NFS 启动后 `rx_bytes=1246592`、`rx_packets=1126`、`rx_errors=0`、`tx_bytes=153758`、`tx_packets=738`、`tx_errors=0` |
| `/sys/class/tty` | `console ptmx ptyp* tty tty0..tty63 ttyAMA0..ttyAMA3 ttyp*` |
| `/sys/class/mmc_host/mmc0/mmc0:4567/` | `name=QEMU!`、`type=SD`、`manfid=0x0000aa`、`oemid=0x5859`、`serial=0xdeadbeef`、`date=02/2006`、`hwrev=0x0`、`fwrev=0x1`、`preferred_erase_size=4194304`、`erase_size=512` |
| `/sys/class/thermal` | **不存在**。`thermal_zone0/temp` 打开失败：QEMU vexpress 未提供热区，讲义中"读温度"一步在模拟平台无法完成（真实板可读） |

## 6. /sys/devices 真实拓扑

| 设备 | sysfs 物理路径 |
|---|---|
| eth0（lan9118） | `/sys/devices/platform/bus@40000000/bus@40000000:motherboard-bus@40000000/4e000000.ethernet/net/eth0` |
| mmcblk0（mmci） | `/sys/devices/platform/bus@40000000/bus@40000000:motherboard-bus@40000000/bus@40000000:motherboard-bus@40000000:iofpga@7,00000000/10005000.mmci/mmc_host/mmc0/mmc0:4567/block/mmcblk0` |
| ttyAMA0（PL011） | `.../iofpga@7,00000000/10009000.uart/tty/ttyAMA0` |

`/sys/bus/amba/devices`：`10005000.mmci`、`10009000.uart`、`1000a000.uart`、`1000b000.uart`、`1000c000.uart`、
`10017000.rtc`、`10004000.aaci`、`10006000.kmi`、`10007000.kmi`、`10011000.timer`、`10012000.timer`、`1000f000.wdt` 等。
`/sys/bus/platform/devices`：`10002000.i2c`、`10016000.i2c`、`1001a000.compact-flash`、`40000000.flash`、
`48000000.psram`、`4e000000.ethernet`、`4f000000.usb`。

驱动绑定证据（`uevent`）：
```
/sys/devices/platform/.../10005000.mmci/uevent
DRIVER=mmci-pl18x
OF_NAME=mmci
OF_FULLNAME=/bus@40000000/motherboard-bus@40000000/iofpga@7,00000000/mmci@5000
OF_COMPATIBLE_0=arm,pl180
OF_COMPATIBLE_1=arm,primecell
AMBA_ID=00041181
MODALIAS=amba:d00041181

/sys/class/mmc_host/mmc0/mmc0:4567/block/mmcblk0/uevent
MAJOR=179 MINOR=0 DEVNAME=mmcblk0 DEVTYPE=disk
```

## 7. /proc/device-tree 定位结果

顶层节点：`aliases arm,hbi arm,vexpress,site bus@40000000 cache-controller@1e00a000 chosen clcd@10020000
compatible cpus dcc hsb@e0000000 interrupt-controller@1e001000 interrupt-parent memory-controller@100e0000
memory-controller@100e1000 memory@60000000 model name pmu reserved-memory scu@1e000000 timer@100e4000
timer@100e6000 watchdog@100e5000 watchdog@1e000620`

- `model` = `V2P-CA9`；`compatible` = `arm,vexpress,v2p-ca9` + `arm,vexpress`（NUL 分隔）；
- 本 DTB 使用 `bus@40000000/motherboard-bus@40000000` 路径，**不存在**讲义老版本中的 `smb/soc` 路径；
- `aliases`：`serial0=/bus@40000000/motherboard-bus@40000000/iofpga@7,00000000/uart@9000`，另有 `i2c0 i2c1 serial1..3`。

按 compatible 反查节点（`grep -rl`）：

| compatible | 命中的 DT 节点 |
|---|---|
| `arm,pl180` | `/proc/device-tree/bus@40000000/motherboard-bus@40000000/iofpga@7,00000000/mmci@5000/compatible` |
| `smsc,lan9118` | `/proc/device-tree/bus@40000000/motherboard-bus@40000000/ethernet@3,02000000/compatible` |
| `arm,pl011` | `iofpga@7,00000000/uart@9000`、`uart@a000`、`uart@b000`、`uart@c000` 四处 |
| `arm,vexpress` | 顶层 compatible、motherboard-bus、psram、sysreg、gpio、flash、compact-flash、mcc、dcc 节点 |

节点属性（hexdump 读大端）：

| 节点 | compatible | reg | interrupts | status |
|---|---|---|---|---|
| `iofpga@7,00000000/mmci@5000` | `arm,pl180` + `arm,primecell` | `00 00 50 00 00 00 10 00`（基址 0x00005000，长度 0x1000） | `00 00 00 09 00 00 00 0a`（IRQ 9、10 → 内核逻辑 IRQ 35、36） | 无该属性（默认 enabled） |
| `ethernet@3,02000000` | `smsc,lan9118` + `smsc,lan9115` | `00 00 00 03 02 00 00 00 00 01 00 00`（CS3 + 0x02000000，长度 0x10000） | `00 00 00 0f`（IRQ 15 → 内核 IRQ 47） | 无该属性 |
| `iofpga@7,00000000/uart@9000` | `arm,pl011` + `arm,primecell` | `00 00 90 00 00 00 10 00`（0x9000 长度 0x1000） | — | 无该属性 |

`chosen/bootargs` 与 `/proc/cmdline` 一致（本次为 NFS root 参数）。

## 8. 内核侧印证

`/proc/interrupts`：
```
30:  529  GIC-0  47 Level  eth0
35:   58  GIC-0  41 Level  mmci-pl18x (cmd)
38/39/40/41        ttyAMA0..ttyAMA3 (PL011)
```

`/proc/iomem`：
```
10005000-10005fff : mmci@5000 / 10005000.mmci mmci@5000
10009000-10009fff : uart@9000 / 10009000.uart uart@9000
1000a000-1000afff : uart@a000
1000b000-1000bfff : uart@b000
```

`dmesg`：
```
Serial: AMBA PL011 UART driver
mmci-pl18x 10005000.mmci: Got CD GPIO / Got WP GPIO
mmci-pl18x 10005000.mmci: mmc0: PL181 manf 41 rev0 at 0x10005000 irq 35,36 (pio)
10009000.uart: ttyAMA0 at MMIO 0x10009000 (irq = 38) is a PL011 rev1
mmc0: new SD card at address 4567
mmcblk0: mmc0:4567 QEMU! 1.00 GiB
mmcblk0: p1 p2 p3
```

## 9. 结论与差异记录

1. `/dev` 全部由 `devtmpfs` 自动创建，实验 6 手工 `mknod` 的时代已经不需要——只要内核开了 `CONFIG_DEVTMPFS`/`CONFIG_DEVTMPFS_MOUNT`。
2. 定位一个设备的完整链条：`/proc/device-tree`（硬件描述）→ `/sys/bus/*/devices`（总线枚举）→ `/sys/devices/...`（真实对象路径与 `uevent`）→ `/dev`（用户可见节点）。
3. QEMU 平台差异：`/sys/class/thermal` 缺失（无热区）；`flash` 走 `mtd`（`/dev/mtdblock0/1`）而非 SD；SD 卡 identity 是 QEMU 伪造（`name=QEMU!`、`serial=0xdeadbeef`）；`preferred_erase_size=4 MiB` 也是模拟值。
4. `mmci` 的 DT `interrupts` 是 9、10（PL180 的两个中断），内核逻辑 IRQ 展示为 35、36，可见 DT 中断号与 Linux 逻辑号不是同一套编号。