#!/usr/bin/env python3
"""Lab5: load zImage+DTB via TFTP from U-Boot and boot with bootz, capture full log."""
import os, pty, select, subprocess, sys, time, re

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LOGD = os.path.join(BASE, "logs", "03-kernel")
RAW  = os.path.join(LOGD, "07-uboot-bootz-session.log")
UBOOT = os.path.join(BASE, "build", "u-boot", "u-boot")
SDIMG = os.path.join(BASE, "images", "sd.img")

buf = []
def log(s):
    buf.append(s)
    sys.stdout.write(s)
    sys.stdout.flush()

def build_cmd(use_sd):
    cmd = ["qemu-system-arm", "-M", "vexpress-a9", "-m", "128M",
           "-display", "none", "-serial", "stdio",
           "-net", "tap,ifname=tap0,script=no,downscript=no",
           "-net", "nic,model=lan9118",
           "-kernel", UBOOT]
    if use_sd:
        cmd += ["-drive", "file=%s,format=raw,if=sd" % SDIMG]
    return cmd

def start(use_sd):
    m, s = pty.openpty()
    p = subprocess.Popen(build_cmd(use_sd), stdin=s, stdout=s, stderr=s,
                         preexec_fn=os.setsid, close_fds=True)
    os.close(s)
    return p, m

def read_until(fd, patterns, timeout, label=""):
    """read until any regex matches; returns (matched_pattern_or_None, text)"""
    text = ""
    end = time.time() + timeout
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

def send(fd, data, delay=0.4):
    log("\n[HOST-SEND] %s\n" % data.strip())
    os.write(fd, (data + "\r").encode())
    time.sleep(delay)

def main():
    use_sd = os.path.exists(SDIMG)
    log("=== lab5 boot session start %s ===\n" % time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    log("qemu cmd: %s\n" % " ".join(build_cmd(use_sd)))
    p, fd = start(use_sd)
    try:
        # wait for U-Boot prompt; interrupt autoboot if countdown appears
        pat, txt = read_until(fd, [r"=>\s*$", r"Hit any key"], 25, "uboot")
        if pat and "Hit any key" in pat:
            os.write(fd, b" ")
            pat2, txt2 = read_until(fd, [r"=>\s*$"], 20)
        log("\n[STATE] U-Boot prompt=%s\n" % bool(pat))

        cmds = [
            "setenv ipaddr 192.168.0.100",
            "setenv serverip 192.168.0.1",
            "setenv netmask 255.255.255.0",
            "setenv bootargs console=ttyAMA0",
            "printenv ipaddr serverip bootargs",
            "ping 192.168.0.1",
            "tftp 0x61000000 zImage",
            "tftp 0x62000000 vexpress-v2p-ca9.dtb",
            "setenv bootargs console=ttyAMA0",
            "bootz 0x61000000 - 0x62000000",
        ]
        for c in cmds:
            send(fd, c)
            if c.startswith("bootz"):
                pat3, t3 = read_until(fd, [r"Kernel panic", r"---\[ end Kernel panic"], 120)
                log("\n[STATE] kernel panic observed=%s\n" % bool(pat3))
            elif c.startswith("tftp"):
                read_until(fd, [r"Bytes transferred = \d+", r"=>\s*$"], 40)
            elif c.startswith("ping"):
                read_until(fd, [r"is alive|is not alive|=>\s*$"], 25)
            else:
                read_until(fd, [r"=>\s*$"], 8)
        read_until(fd, [r"NEVER"], 8)
    finally:
        try:
            os.killpg(os.getpgid(p.pid), 9)
        except Exception:
            pass
        log("\n=== lab5 boot session end %s ===\n" % time.strftime("%Y-%m-%dT%H:%M:%S%z"))
        with open(RAW, "w", encoding="utf-8", errors="replace") as f:
            f.write("".join(buf))
        print("\n[SAVED] %s" % RAW)

if __name__ == "__main__":
    main()