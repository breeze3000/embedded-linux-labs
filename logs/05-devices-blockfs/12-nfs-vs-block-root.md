# NFS root 与块设备 root 差异记录（实验 6 vs 实验 8）

同一套 BusyBox 用户空间、同一内核（Linux 6.1.193 zImage），只换根文件系统来源，对比结果如下。

## 1. 启动参数与依赖

| 维度 | NFS root（实验 6） | 块设备 root（实验 8） |
|---|---|---|
| bootargs | `console=ttyAMA0 root=/dev/nfs ip=192.168.0.100:192.168.0.1:192.168.0.1:255.255.255.0::eth0:off nfsroot=192.168.0.1:/home/user/embedded-linux-labs/nfsroot,nfsvers=3,tcp rw` | `console=ttyAMA0 root=/dev/mmcblk0p2 rootwait ro` |
| 内核与 DTB 来源 | TFTP（`tftp 0x61000000 zImage`，需 host 侧 `tftpd` + TAP 桥） | SD 卡 FAT 分区（`fatload mmc 0:1 ...`） |
| 网络依赖 | **必需**。要 TAP 设备、`br0 192.168.0.1/24`、NAT、`tftpd-hpa`、`nfs-kernel-server`、`/etc/exports` 的 `no_root_squash` | **不需要**。实验 8 启动的 QEMU 命令里没有任何 `-net` 参数，网卡存在但零收零发 |
| 主机侧服务 | rpcbind / mountd / statd / nfsdcld / idmapd + tftpd | 无 |
| 启动耗时/耦合 | 依赖主机 exports 配置正确，`showmount`/防火墙/`subtree_check` 都可能使启动失败 | 镜像自带，插卡即可，无跨机耦合 |
| 根设备 | `/dev/root` → NFS 挂载 | `/dev/root` → `179:2`（`mmcblk0p2`，`VFS: Mounted root (squashfs filesystem) readonly`） |

## 2. 根文件系统属性

| 维度 | NFS root | SquashFS on MMC |
|---|---|---|
| `/proc/mounts` 根行 | NFS 协议挂载，`rw` 可写 | `/dev/root / squashfs ro,relatime,errors=continue`，**只读** |
| 容量 | 等于主机目录，随主机磁盘 | 745472 B 镜像，`df` 显示 768K/768K 100%（压缩蓝本大小） |
| 写根目录 | 直接可写（如 `echo x > /ro-root-probe.txt` 成功） | `Read-only file system`（`touch /etc/ro-probe` 同样失败） |
| 可写区 | 全部目录天然可写，`/tmp` `/var/log` 无需特殊处理 | 必须自建 tmpfs：`/run` `/var/run` `/var/log` `/tmp`；纯数据落盘用 ext4 `/data` |
| 内容更新方式 | 主机上直接改 `nfsroot/`，目标机重启即生效 | 改 `build/sdrootfs` → 重做 `mksquashfs` → 用 loop 重写 p2 → 重启 |
| 数据持久性 | 即时写回主机文件系统 | 写 `/data`（ext4, journal）后 `sync` 才保证落盘；未 flush 即断电会丢，热重启由 `EXT4-fs: recovery complete` 回放 |

## 3. 内核能力要求

| 能力 | NFS root | 块 root |
|---|---|---|
| `CONFIG_NFS_FS` / `CONFIG_ROOT_NFS` / `CONFIG_IP_PNP` | 必需 | 不需要 |
| `CONFIG_MMC` / `CONFIG_MMC_ARMMMCI` | 可选（实验 7 探索要用） | **必需** |
| `CONFIG_SQUASHFS` / `CONFIG_SQUASHFS_ZLIB` | 不需要 | **必需** |
| `CONFIG_EXT4_FS` | 不需要 | 必需（`/data`） |
| `CONFIG_TMPFS` / `CONFIG_DEVTMPFS` | 需要 | 需要，且只读根下更要紧 |
| `rootwait` | 不适用（网卡探测后 NFS 才可用，内核内置等待） | **必需**，MMC 异步探测 |

## 4. init 脚本行为差异

| 步骤 | NFS root 的 rcS | SD root 的 rcS |
|---|---|---|
| 头部 | 无特殊处理，直接挂 `/proc` `/sys` `/dev` | 先声明"只读根"，再挂 tmpfs 于 `/run /var/run /var/log /tmp` |
| `/data` | 不存在 | 轮询 `/dev/mmcblk0p3` 后 `mount -t ext4 -o rw,noatime`，成功打印 `rcS: /data mounted from /dev/mmcblk0p3 (ext4)` |
| 日志 | `/var/log` 直写主机目录 | `/var/log/upload.log`（tmpfs，重启即清），长期数据放 `/data/logs` |
| httpd | 存在 `/www` 时启动 | 同，但在只读根上只能读不能改页面 |

## 5. 结论

1. **开发期用 NFS root**：改文件不用重做镜像，迭代最快，代价是网络与主机服务全链路都得对。
2. **交付期用块设备 root**：FAT 放 kernel/DTB + SquashFS 只读根 + ext4 数据区 + tmpfs 临时区，即讲义推荐的混合布局，整卡自举、抗掉电、可重复烧写。
3. 迁移本身没有技术门槛，真正要改的是三件小事：`bootargs` 里 `root=` 与 `rootwait`、给只读根补 tmpfs 可写区、把持久数据搬到 ext4 分区并在重启前 `sync`。
4. 本次日志中 08 的失败与 09 的成功正好把"为什么要有可写持久分区 + sync"这条讲清楚了。