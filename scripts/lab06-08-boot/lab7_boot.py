#!/usr/bin/env python3
"""Lab7: explore hardware devices (/dev, /sys, /proc/device-tree) on vexpress-a9, NFS root."""
import os, pty, select, subprocess, sys, time, re

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LOGD = os.path.join(BASE, "logs", "05-devices-blockfs")
RAW  = os.path.join(LOGD, "02-lab7-device-exploration.log")
UBOOT = os.path.join(BASE, "build", "u-boot", "u-boot")
SDIMG = os.path.join(BASE, "images", "sd.img")
NFSROOT = os.path.join(BASE, "nfsroot")
DEADLINE = time.time() + 460

buf = []
def log(s):
    buf.append(s); sys.stdout.write(s); sys.stdout.flush()

BOOTARGS = ("console=ttyAMA0 root=/dev/nfs "
            "ip=192.168.0.100:192.168.0.1:192.168.0.1:255.255.255.0::eth0:off "
            "nfsroot=192.168.0.1:%s,nfsvers=3,tcp rw" % NFSROOT)

def qemu_cmd():
    return ["qemu-system-arm", "-M", "vexpress-a9", "-m", "128M",
            "-display", "none", "-serial", "stdio",
            "-net", "tap,ifname=tap0,script=no,downscript=no",
            "-net", "nic,model=lan9118",
            "-drive", "file=%s,format=raw,if=sd" % SDIMG,
            "-kernel", UBOOT]

def read_until(fd, patterns, timeout):
    text = ""
    end = min(time.time() + timeout, DEADLINE)
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.4)
        if fd in r:
            try:
                chunk = os.read(fd, 8192)
            except OSError:
                break
            if not chunk:
                break
            d = chunk.decode("utf-8", "replace")
            text += d; log(d)
            for pat in patterns:
                if re.search(pat, text):
                    return pat, text
    return None, text

def send(fd, data, delay=0.25):
    log("\n[HOST-SEND] %s\n" % data)
    os.write(fd, (data + "\r").encode())
    time.sleep(delay)

PROMPT = r"vexpress:.*#\s*$"

CMDS = [
 # ---- A. /dev layout ----
 "echo LAB7_START",
 "cat /proc/cmdline",
 "ls /dev | tr '\\n' ' '; echo",
 "ls -l /dev/console /dev/null /dev/zero /dev/ttyAMA0 /dev/tty /dev/ptmx 2>&1",
 "ls -l /dev/mmcblk* 2>&1",
 "ls /dev/pty* 2>/dev/null | head -4",
 "cat /proc/devices",
 # ---- B. character device access ----
 "echo LAB7_CHARDEV_WRITE_TO_TTYAMA0 > /dev/ttyAMA0",
 "dd if=/dev/zero of=/dev/null bs=1024 count=200 2>&1 | tail -1",
 "dd if=/dev/urandom bs=16 count=1 2>/dev/null | hexdump -C",
 "cat /proc/tty/drivers | head -8",
 "ls -l /proc/self/fd/0 /proc/self/fd/1 2>&1",
 # ---- C. block device: /sys/block attributes ----
 "cat /proc/partitions",
 "cat /sys/block/mmcblk0/dev; cat /sys/block/mmcblk0/size; cat /sys/block/mmcblk0/ro; cat /sys/block/mmcblk0/removable",
 "cat /sys/block/mmcblk0/queue/rotational; cat /sys/block/mmcblk0/queue/physical_block_size; cat /sys/block/mmcblk0/queue/scheduler",
 "for p in mmcblk0p1 mmcblk0p2 mmcblk0p3; do echo -n \"$p start=\"; cat /sys/block/mmcblk0/$p/start; echo -n \"$p size=\"; cat /sys/block/mmcblk0/$p/size; done",
 "readlink -f /sys/block/mmcblk0",
 # ---- D. block device access with dd + hexdump ----
 "dd if=/dev/mmcblk0 bs=512 count=1 2>/dev/null | hexdump -C | head -6",
 "dd if=/dev/mmcblk0 bs=512 count=1 2>/dev/null | hexdump -C | tail -8",
 "dd if=/dev/mmcblk0p1 bs=512 count=1 2>/dev/null | hexdump -C | head -4",
 "dd if=/dev/mmcblk0 bs=1024 skip=64 count=1 2>/dev/null | hexdump -C | head -4",
 "dd if=/dev/mmcblk0 bs=1024 skip=128 count=1 2>/dev/null | hexdump -C | head -4",
 # ---- E. /sys/class ----
 "ls /sys/class | tr '\\n' ' '; echo",
 "ls /sys/class/net",
 "for f in address ifindex mtu type flags; do echo -n \"eth0/$f=\"; cat /sys/class/net/eth0/$f; done",
 "for f in rx_bytes rx_packets rx_errors tx_bytes tx_packets tx_errors; do echo -n \"eth0/$f=\"; cat /sys/class/net/eth0/statistics/$f; done",
 "cat /sys/class/net/eth0/speed 2>&1; cat /sys/class/net/eth0/operstate 2>&1; cat /sys/class/net/lo/address",
 "ls /sys/class/mmc_host; ls /sys/class/mmc_host/mmc0",
 "ls /sys/class/thermal; echo -n 'temp='; cat /sys/class/thermal/thermal_zone0/temp 2>&1; echo -n 'type='; cat /sys/class/thermal/thermal_zone0/type 2>&1",
 "ls /sys/class/tty | tr '\\n' ' '; echo",
 # ---- F. /sys/bus/mmc/devices (SD card identity) ----
 "ls /sys/bus/mmc/devices",
 "for f in name type oemid manfid serial date fwrev hwrev preferred_erase_size erase_size; do echo -n \"$f=\"; cat /sys/bus/mmc/devices/mmc0:*/$f 2>/dev/null || echo NA; done",
 "cat /sys/bus/mmc/devices/mmc0:*/block/mmcblk0/size 2>/dev/null; cat /sys/bus/mmc/devices/mmc0:*/block/mmcblk0/dev 2>/dev/null",
 # ---- G. /sys/devices: physical topology ----
 "ls /sys/devices/platform | tr '\\n' ' '; echo",
 "ls /sys/bus/amba/devices | tr '\\n' ' '; echo",
 "ls /sys/bus/platform/devices | tr '\\n' ' '; echo",
 "readlink -f /sys/class/net/eth0",
 "readlink -f /sys/class/mmc_host/mmc0/mmc0:*/block/mmcblk0 2>/dev/null",
 "readlink -f /sys/class/tty/ttyAMA0",
 "ls /sys/devices/platform/amba | tr '\\n' ' '; echo",
 # ---- H. driver binding evidence ----
 "cat /proc/interrupts | head -12",
 "grep -i -E 'mmci|mmc0|lan9118|smsc|pl011|uart' /proc/iomem | head -8",
 "dmesg | grep -i -E 'mmc|lan91|pl011|amba' | head -20",
 # ---- I. /proc/device-tree discovery ----
 "ls /proc/device-tree | tr '\\n' ' '; echo",
 "tr -d '\\000' < /proc/device-tree/model; echo",
 "tr -d '\\000' < /proc/device-tree/compatible; echo",
 "ls /proc/device-tree/smb | tr '\\n' ' '; echo",
 "ls /proc/device-tree/smb/soc | tr '\\n' ' '; echo",
 "ls /proc/device-tree/smb/motherboard | tr '\\n' ' '; echo",
 "grep -rl 'arm,pl180' /proc/device-tree 2>/dev/null",
 "grep -rl 'smsc,lan9118' /proc/device-tree 2>/dev/null",
 "grep -rl 'arm,pl011' /proc/device-tree 2>/dev/null",
 "grep -rl 'arm,vexpress' /proc/device-tree 2>/dev/null",
 "for d in $(ls -d /proc/device-tree/smb/soc/*mmci* /proc/device-tree/smb/soc/*serial* 2>/dev/null); do echo \"== $d\"; echo -n 'compatible: '; tr -d '\\000' < $d/compatible; echo; echo -n 'reg: '; hexdump -C $d/reg; echo -n 'status: '; tr -d '\\000' < $d/status 2>/dev/null; echo; done",
 "for d in $(ls -d /proc/device-tree/smb/motherboard/*ethernet* 2>/dev/null); do echo \"== $d\"; echo -n 'compatible: '; tr -d '\\000' < $d/compatible; echo; echo -n 'reg: '; hexdump -C $d/reg; done",
 "ls /proc/device-tree/aliases | tr '\\n' ' '; echo",
 "for a in /proc/device-tree/aliases/*; do echo -n \"$(basename $a)=\"; tr -d '\\000' < $a; echo; done | head -12",
 "cat /proc/device-tree/chosen/bootargs 2>/dev/null | tr -d '\\000'; echo",
 # ---- J. summary marker ----
 "echo LAB7_VERIFY_DONE",
]

def main():
    log("=== lab7 device exploration session start %s ===\n" % time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    log("qemu cmd: %s\n" % " ".join(qemu_cmd()))
    log("bootargs: %s\n\n" % BOOTARGS)
    m, s = pty.openpty()
    p = subprocess.Popen(qemu_cmd(), stdin=s, stdout=s, stderr=s,
                         preexec_fn=os.setsid, close_fds=True)
    os.close(s)
    fd = m
    ok = {"uboot": False, "shell": False, "done": False}
    try:
        pat, _ = read_until(fd, [r"=>\s*$", r"Hit any key"], 30)
        if pat and "Hit any key" in pat:
            os.write(fd, b" ")
            read_until(fd, [r"=>\s*$"], 20)
        ok["uboot"] = True
        for c in ["setenv ipaddr 192.168.0.100", "setenv serverip 192.168.0.1",
                  "setenv bootargs " + BOOTARGS,
                  "tftp 0x61000000 zImage", "tftp 0x62000000 vexpress-v2p-ca9.dtb",
                  "bootz 0x61000000 - 0x62000000"]:
            send(fd, c)
            if c.startswith("bootz"):
                read_until(fd, [r"rcS: pseudo filesystems mounted", r"Kernel panic"], 110)
            elif c.startswith("tftp"):
                read_until(fd, [r"Bytes transferred = \d+", r"=>\s*$"], 60)
            else:
                read_until(fd, [r"=>\s*$"], 20)
        pat, _ = read_until(fd, [PROMPT], 40)
        ok["shell"] = bool(pat)
        for c in CMDS:
            send(fd, c)
            read_until(fd, [PROMPT], 20)
            if c == "echo LAB7_VERIFY_DONE":
                ok["done"] = True
    finally:
        try:
            os.killpg(os.getpgid(p.pid), 9)
        except Exception:
            pass
        time.sleep(0.5)
        log("\n=== session end %s state=%s ===\n" % (time.strftime("%Y-%m-%dT%H:%M:%S%z"), ok))
        with open(RAW, "w", encoding="utf-8", errors="replace") as f:
            f.write("".join(buf))
        print("\n[SAVED] %s" % RAW)

if __name__ == "__main__":
    main()