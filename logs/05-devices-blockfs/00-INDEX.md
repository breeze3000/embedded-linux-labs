# 05-devices-blockfs —— 实验 7 / 实验 8 日志索引

## 实验 7 访问硬件设备
- 01-precheck.log            前置状态与资源占用检查
- 02-lab7-device-exploration.log  主会话：/dev、/sys、/proc/device-tree、dd/hexdump 设备访问
- 03-lab7-device-tree-detail.log  补充会话：mmci/lan9118/pl011 节点属性与 uevent
- 10-lab7-summary.md         实验 7 报告（设备清单、sysfs 拓扑、DT 定位、中断/IOMEM/dmesg）

## 实验 8 块文件系统
- 04-lab8-prepare.log        sd.img 独占检查、分区表、工具版本
- 05-lab8-sdrootfs.log       build/sdrootfs 构建与 rcS 改造
- 06-lab8-images.log         SquashFS 制作、p2 写入、p3 ext4、p1 zImage/DTB
- 07-lab8-sd-boot-session.log      首次 SD 根启动验证（U-Boot saveenv/reset + 功能验证）
- 08-lab8-sd-reboot-persistence.log 第二次启动（自动 SD 启动、无网络），记录未 sync 数据丢失现象
- 09-lab8-data-persistence.log     sync + 热重启后 /data 数据持久性验证（含 journal recovery）
- 11-lab8-summary.md         实验 8 报告

## 对比
- 12-nfs-vs-block-root.md    NFS root 与块设备 root 的差异记录

## 脚本
- /home/user/embedded-linux-labs/lab/lab7_boot.py
- /home/user/embedded-linux-labs/lab/lab7b_boot.py
- /home/user/embedded-linux-labs/lab/lab8_boot.py
- /home/user/embedded-linux-labs/lab/lab8b_boot.py
- /home/user/embedded-linux-labs/lab/lab8c_boot.py

## 镜像与产物
- /home/user/embedded-linux-labs/images/sd.img         1 GiB，p1 vfat boot / p2 squashfs rootfs / p3 ext4 data
- /home/user/embedded-linux-labs/images/rootfs.squashfs 745472 B，SQUASHFS 4:0 gzip
- /home/user/embedded-linux-labs/build/sdrootfs         SD 根文件系统目录（含 rcS 与 rcS.nfs-orig）
