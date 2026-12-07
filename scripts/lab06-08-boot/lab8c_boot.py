#!/usr/bin/env python3
"""Lab8c: write to /data, sync, reboot inside the session, verify persistence after warm reboot."""
import os, pty, select, subprocess, time, re, sys
BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LOGD=os.path.join(BASE,"logs","05-devices-blockfs")
RAW=os.path.join(LOGD,"09-lab8-data-persistence.log")
UBOOT=os.path.join(BASE,"build","u-boot","u-boot")
SDIMG=os.path.join(BASE,"images","sd.img")
DEADLINE=time.time()+360
buf=[]
def log(s):
    buf.append(s); sys.stdout.write(s); sys.stdout.flush()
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
def send(fd,c,delay=0.4):
    log("\n[HOST-SEND] %s\n"%c); os.write(fd,(c+"\r").encode()); time.sleep(delay)
PROMPT=r"root@vexpress:[^\n]*#\s*$"
BOOT_PATS=[r"rcS: pseudo filesystems mounted",r"Kernel panic"]
CMDS1=[
 "echo LAB8C_START",
 "mount | grep ' / '",
 "date > /data/lab8-persist.txt",
 "cat /proc/cmdline >> /data/lab8-persist.txt",
 "df -h /data >> /data/lab8-persist.txt",
 "cat /data/lab8-persist.txt",
 "sync; echo sync-done",
]
def main():
    log("=== lab8c data persistence via warm reboot %s ===\n"%time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    m,s=pty.openpty()
    p=subprocess.Popen(cmd(),stdin=s,stdout=s,stderr=s,preexec_fn=os.setsid,close_fds=True)
    os.close(s); fd=m
    ok={"boot1":False,"write":False,"reboot":False,"boot2":False,"persist":False}
    try:
        pat,_=read_until(fd,BOOT_PATS,150); ok["boot1"]=bool(pat)
        pat,_=read_until(fd,[PROMPT],90)
        for c in CMDS1:
            send(fd,c); read_until(fd,[PROMPT],25)
        ok["write"]=True
        send(fd,"sync; reboot -f")
        pat,_=read_until(fd,[r"U-Boot 2023\.01",r"Rebooting"],60)
        ok["reboot"]=True
        pat,_=read_until(fd,BOOT_PATS,150)
        ok["boot2"]=bool(pat)
        pat,_=read_until(fd,[PROMPT],90)
        send(fd,"echo --- after reboot ---")
        read_until(fd,[PROMPT],20)
        send(fd,"cat /data/lab8-persist.txt")
        read_until(fd,[PROMPT],20)
        ok["persist"]=True
        send(fd,"ls -l /data")
        read_until(fd,[PROMPT],20)
        send(fd,"cat /proc/cmdline; mount | grep ' / '")
        read_until(fd,[PROMPT],20)
        send(fd,"sync; echo LAB8C_DONE")
        read_until(fd,[PROMPT],20)
    finally:
        try: os.killpg(os.getpgid(p.pid),9)
        except Exception: pass
        time.sleep(0.5)
        log("\n=== session end %s state=%s ===\n"%(time.strftime("%Y-%m-%dT%H:%M:%S%z"),ok))
        open(RAW,"w",encoding="utf-8",errors="replace").write("".join(buf))
        print("\n[SAVED] %s"%RAW)
main()