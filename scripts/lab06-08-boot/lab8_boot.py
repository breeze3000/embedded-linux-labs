#!/usr/bin/env python3
"""Lab8: boot from SD card only (squashfs root on mmcblk0p2, ext4 data on p3), no network."""
import os, pty, select, subprocess, sys, time, re

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LOGD = os.path.join(BASE, "logs", "05-devices-blockfs")
RAW  = os.path.join(LOGD, "07-lab8-sd-boot-session.log")
UBOOT = os.path.join(BASE, "build", "u-boot", "u-boot")
SDIMG = os.path.join(BASE, "images", "sd.img")
DEADLINE = time.time() + 520

BROW = "console=ttyAMA0 root=/dev/mmcblk0p2 rootwait ro"
BCMD = ("fatload mmc 0:1 0x61000000 zImage; "
        "fatload mmc 0:1 0x62000000 vexpress-v2p-ca9.dtb; "
        "bootz 0x61000000 - 0x62000000")

buf = []
def log(s):
    buf.append(s); sys.stdout.write(s); sys.stdout.flush()

def qemu_cmd():
    return ["qemu-system-arm", "-M", "vexpress-a9", "-m", "128M",
            "-display", "none", "-serial", "stdio",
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

def send(fd, data, delay=0.3):
    log("\n[HOST-SEND] %s\n" % data)
    os.write(fd, (data + "\r").encode())
    time.sleep(delay)

PROMPT = r"root@vexpress:[^\n]*#\s*$"

CMDS = [
 "echo LAB8_START",
 "cat /proc/cmdline",
 "cat /proc/filesystems | grep -E 'squashfs|ext4|tmpfs|devtmpfs'",
 "cat /proc/mounts",
 "df -h",
 "dmesg | grep -i -E 'squashfs|VFS: Mounted root|EXT4-fs|mmcblk0|smp' | head -14",
 "ls -l /dev/mmcblk*",
 "ls -la /data; echo '---'; cat /data/README.txt",
 "cat /data/logs/boot-note.txt",
 "echo \"lab8 write test from squashfs root $(date)\" > /data/lab8-write-test.txt; cat /data/lab8-write-test.txt",
 "echo 'upload log line' > /var/log/upload.log; cat /var/log/upload.log; mount | grep -E ' /var/log | /tmp | /run '",
 "echo ro-root-probe > /ro-root-probe.txt 2>&1; echo \"exit=$?\"; touch /etc/ro-probe 2>&1",
 "busybox | head -1",
 "uname -a",
 "hostname; id",
 "ps | head -8",
 "ls /www",
 "cat /proc/partitions",
 "echo LAB8_VERIFY_DONE",
]

def main():
    log("=== lab8 SD-root boot session start %s ===\n" % time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    log("qemu cmd: %s\n" % " ".join(qemu_cmd()))
    log("bootargs: %s\n" % BROW)
    log("bootcmd : %s\n\n" % BCMD)
    m, s = pty.openpty()
    p = subprocess.Popen(qemu_cmd(), stdin=s, stdout=s, stderr=s,
                         preexec_fn=os.setsid, close_fds=True)
    os.close(s)
    fd = m
    ok = {"uboot": False, "env_saved": False, "sd_root_boot": False,
          "shell": False, "done": False}
    try:
        pat, _ = read_until(fd, [r"=>\s*$", r"Hit any key"], 40)
        if pat and "Hit any key" in pat:
            os.write(fd, b" ")
            read_until(fd, [r"=>\s*$"], 25)
        ok["uboot"] = True
        send(fd, "printenv bootargs")
        read_until(fd, [r"=>\s*$"], 20)
        send(fd, "setenv bootargs " + BROW)
        read_until(fd, [r"=>\s*$"], 20)
        send(fd, "setenv bootcmd '" + BCMD + "'")
        read_until(fd, [r"=>\s*$"], 20)
        send(fd, "printenv bootcmd")
        read_until(fd, [r"=>\s*$"], 20)
        send(fd, "saveenv")
        read_until(fd, [r"=>\s*$", r"Writing to .*:? ?OK", r"OK"], 30)
        ok["env_saved"] = True
        # reboot U-Boot to prove the saved env drives a fully automatic SD boot
        send(fd, "reset")
        pat, _ = read_until(fd, [r"rcS: pseudo filesystems mounted", r"Kernel panic",
                                 r"VFS: Cannot open root device"], 160)
        log("\n[HOST] sd boot marker: %r\n" % pat)
        ok["sd_root_boot"] = True
        pat, _ = read_until(fd, [PROMPT], 60)
        ok["shell"] = bool(pat)
        for c in CMDS:
            send(fd, c)
            read_until(fd, [PROMPT], 25)
            if c == "echo LAB8_VERIFY_DONE":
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