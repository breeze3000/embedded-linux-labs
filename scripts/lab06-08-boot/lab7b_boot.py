import os
#!/usr/bin/env python3
import lab7_boot as L
L.RAW = os.path.join(BASE, "logs/05-devices-blockfs/03-lab7-device-tree-detail.log")
MB = "/proc/device-tree/bus@40000000/motherboard-bus@40000000"
FPGA = MB + "/iofpga@7,00000000"
L.CMDS = [
 "echo LAB7B_START",
 "for f in address ifindex mtu type flags; do echo -n \"eth0/$f=\"; cat /sys/class/net/eth0/$f; done",
 "ls " + MB + " | tr '\\n' ' '; echo",
 "ls " + FPGA + " | tr '\\n' ' '; echo",
 "D=" + FPGA + "/mmci@5000; echo \"== $D\"; echo -n 'compatible: '; tr -d '\\000' < $D/compatible; echo; echo -n 'reg: '; hexdump -C $D/reg; echo -n 'interrupts: '; hexdump -C $D/interrupts; echo -n 'status: '; tr -d '\\000' < $D/status; echo",
 "E=" + MB + "/ethernet@3,02000000; echo \"== $E\"; echo -n 'compatible: '; tr -d '\\000' < $E/compatible; echo; echo -n 'reg: '; hexdump -C $E/reg; echo -n 'interrupts: '; hexdump -C $E/interrupts; echo -n 'local-mac: '; hexdump -C $E/local-mac-address 2>/dev/null",
 "U=" + FPGA + "/uart@9000; echo \"== $U\"; echo -n 'compatible: '; tr -d '\\000' < $U/compatible; echo; echo -n 'reg: '; hexdump -C $U/reg",
 "cat /sys/class/mmc_host/mmc0/mmc0:4567/block/mmcblk0/uevent",
 "cat /sys/devices/platform/bus@40000000/bus@40000000:motherboard-bus@40000000/bus@40000000:motherboard-bus@40000000:iofpga@7,00000000/10005000.mmci/uevent",
 "ls " + FPGA + "/*/ 2>/dev/null | head -20",
 "echo LAB7B_DONE",
]
L.main()