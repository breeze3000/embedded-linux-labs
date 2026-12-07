#!/usr/bin/env python3
"""Lab6: boot the vexpress kernel with an NFS root filesystem built from BusyBox."""
import os, pty, select, subprocess, sys, time, re

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LOGD = os.path.join(BASE, "logs", "04-busybox-nfs")
RAW  = os.path.join(LOGD, "07-nfs-boot-session.log")
UBOOT = os.path.join(BASE, "build", "u-boot", "u-boot")
SDIMG = os.path.join(BASE, "images", "sd.img")
NFSROOT = os.path.join(BASE, "nfsroot")
DEADLINE = time.time() + 140

buf = []
def log(s):
    buf.append(s)
    sys.stdout.write(s)
    sys.stdout.flush()

BOOTARGS = ("console=ttyAMA0 root=/dev/nfs "
            "ip=192.168.0.100:192.168.0.1:192.168.0.1:255.255.255.0::eth0:off "
            "nfsroot=192.168.0.1:%s,nfsvers=3,tcp rw" % NFSROOT)

def qemu_cmd():
    cmd = ["qemu-system-arm", "-M", "vexpress-a9", "-m", "128M",
           "-display", "none", "-serial", "stdio",
           "-net", "tap,ifname=tap0,script=no,downscript=no",
           "-net", "nic,model=lan9118",
           "-kernel", UBOOT]
    if os.path.exists(SDIMG):
        cmd += ["-drive", "file=%s,format=raw,if=sd" % SDIMG]
    return cmd

def read_until(fd, patterns, timeout):
    text = ""
    end = min(time.time() + timeout, DEADLINE)
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.4)
        if fd in r:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            d = chunk.decode("utf-8", "replace")
            text += d
            log(d)
            for pat in patterns:
                if re.search(pat, text):
                    return pat, text
    return None, text

def send(fd, data, delay=0.5):
    log("\n[HOST-SEND] %s\n" % data.strip())
    os.write(fd, (data + "\r").encode())
    time.sleep(delay)

def main():
    log("=== lab6 NFS-root boot session start %s ===\n" % time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    log("qemu cmd: %s\n" % " ".join(qemu_cmd()))
    log("bootargs: %s\n\n" % BOOTARGS)
    m, s = pty.openpty()
    p = subprocess.Popen(qemu_cmd(), stdin=s, stdout=s, stderr=s,
                         preexec_fn=os.setsid, close_fds=True)
    os.close(s)
    fd = m
    state = {}
    try:
        pat, _ = read_until(fd, [r"=>\s*$", r"Hit any key"], 25)
        if pat and "Hit any key" in pat:
            os.write(fd, b" ")
            read_until(fd, [r"=>\s*$"], 15)

        boot_cmds = [
            "setenv ipaddr 192.168.0.100",
            "setenv serverip 192.168.0.1",
            "setenv netmask 255.255.255.0",
            "setenv bootargs " + BOOTARGS,
            "saveenv",
            "printenv bootargs",
            "ping 192.168.0.1",
            "tftp 0x61000000 zImage",
            "tftp 0x62000000 vexpress-v2p-ca9.dtb",
            "bootz 0x61000000 - 0x62000000",
        ]
        for c in boot_cmds:
            send(fd, c)
            if c.startswith("bootz"):
                pat, t = read_until(fd, [r"Kernel panic", r"rcS: pseudo filesystems mounted"], 95)
                state["panic"] = bool(pat and "panic" in pat)
                state["rcs"] = bool(pat and "rcS" in pat)
            elif c.startswith("tftp"):
                read_until(fd, [r"Bytes transferred = \d+", r"=>\s*$"], 40)
            elif c.startswith("ping"):
                read_until(fd, [r"is alive|is not alive|=>\s*$"], 25)
            elif c in ("saveenv", "printenv bootargs"):
                read_until(fd, [r"=>\s*$"], 15)
            else:
                read_until(fd, [r"=>\s*$"], 8)

        # wait for the shell prompt coming from /etc/inittab on ttyAMA0
        pat, t = read_until(fd, [r"\nvexpress:.*# ", r"#\s*$"], 30)
        state["shell"] = bool(pat)

        verify = [
            "echo LAB6_SHELL_OK",
            "/bin/busybox | head -2",
            "uname -a",
            "cat /etc/hostname",
            "ls /",
            "cat /proc/cpuinfo | head -8",
            "free",
            "df -h",
            "mount | grep -E 'nfs|proc|sysfs|devtmpfs'",
            "ps",
            "ifconfig eth0 | head -4",
            "cat /proc/mounts | head -6",
            "wget -q -O - http://127.0.0.1/index.html | head -5",
            "echo LAB6_VERIFY_DONE",
        ]
        for c in verify:
            send(fd, c, 0.8)
            read_until(fd, [r"LAB6_VERIFY_DONE", r"#\s*$"], 12)
        read_until(fd, [r"NEVER"], 3)
    finally:
        state["last_prompt"] = True
        try:
            os.killpg(os.getpgid(p.pid), 9)
        except Exception:
            pass
        log("\n=== session end %s state=%s ===\n" % (time.strftime("%Y-%m-%dT%H:%M:%S%z"), state))
        with open(RAW, "w", encoding="utf-8", errors="replace") as f:
            f.write("".join(buf))
        print("\n[SAVED] %s" % RAW)

if __name__ == "__main__":
    main()