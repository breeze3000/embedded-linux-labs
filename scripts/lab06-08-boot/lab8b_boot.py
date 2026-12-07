#!/usr/bin/env python3
"""Lab8b: second boot - fully automatic SD boot, verify /data persistence and no-network boot."""
import os, pty, select, subprocess, time, re
BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LOGD=os.path.join(BASE,"logs","05-devices-blockfs")
RAW=os.path.join(LOGD,"08-lab8-sd-reboot-persistence.log")
UBOOT=os.path.join(BASE,"build","u-boot","u-boot")
SDIMG=os.path.join(BASE,"images","sd.img")
DEADLINE=time.time()+300
buf=[]
def log(s):
    buf.append(s); print(s,end=""); os.sys.stdout.flush()
def cmd():
    return ["qemu-system-arm","-M","vexpress-a9","-m","128M","-display","none",
            "-serial","stdio","-drive","file=%s,format=raw,if=sd"%SDIMG,"-kernel",UBOOT]
def read_until(fd,pats,timeout):
    text=""; end=min(time.time()+timeout,DEADLINE)
    while time.time()<end:
        r,_,_=select.select([fd],[],[],0.4)
        if fd in r:
            try: ch=os.read(fd,8192)
            except OSError: break
            if not ch: break
            d=ch.decode("utf-8","replace"); text+=d; log(d)
            for p in pats:
                if re.search(p,text): return p,text
    return None,text
PROMPT=r"root@vexpress:[^\n]*#\s*$"
CMDS=[
 "echo LAB8B_START",
 "cat /proc/cmdline",
 "cat /data/lab8-write-test.txt",
 "ls -la /data /data/logs",
 "cat /data/logs/boot-note.txt",
 "mount | grep -E ' / | /data | /var/log '",
 "ifconfig -a 2>&1 | head -6",
 "ls /sys/class/net",
 "cat /proc/net/dev",
 "df -h | head -4",
 "echo LAB8B_DONE",
]
def main():
    log("=== lab8 second boot (automatic, no network) %s ===\n"%time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    log("qemu cmd: %s\n\n"%" ".join(cmd()))
    m,s=pty.openpty()
    p=subprocess.Popen(cmd(),stdin=s,stdout=s,stderr=s,preexec_fn=os.setsid,close_fds=True)
    os.close(s); fd=m
    ok={"autoboot":False,"sd_root":False,"shell":False,"done":False}
    try:
        pat,_=read_until(fd,[r"fatload",r"rcS: pseudo filesystems mounted",r"Kernel panic"],150)
        log("\n[HOST] boot marker: %r\n"%pat)
        ok["autoboot"]=True
        if pat and "rcS" in pat: ok["sd_root"]=True
        pat,_=read_until(fd,[PROMPT],90)
        ok["shell"]=bool(pat)
        for c in CMDS:
            log("\n[HOST-SEND] %s\n"%c)
            os.write(fd,(c+"\r").encode()); time.sleep(0.3)
            read_until(fd,[PROMPT],25)
            if c=="echo LAB8B_DONE": ok["done"]=True
    finally:
        try: os.killpg(os.getpgid(p.pid),9)
        except Exception: pass
        time.sleep(0.5)
        log("\n=== session end %s state=%s ===\n"%(time.strftime("%Y-%m-%dT%H:%M:%S%z"),ok))
        open(RAW,"w",encoding="utf-8",errors="replace").write("".join(buf))
        print("\n[SAVED] %s"%RAW)
main()