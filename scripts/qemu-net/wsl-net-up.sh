#!/bin/bash
# WSL2 adaptation: pre-create bridge + tap as root, then start QEMU as an
# unprivileged user with  -net tap,ifname=tap0,script=no,downscript=no
set -eu
ip link del tap0 2>/dev/null || true
ip link del br0  2>/dev/null || true
ip link add name br0 type bridge
ip addr add 192.168.0.1/24 dev br0
ip link set br0 up
ip tuntap add dev tap0 mode tap user "${SUDO_USER:-$USER}"
ip link set tap0 up
ip link set tap0 master br0
sysctl -qw net.ipv4.ip_forward=1
iptables -t nat -D POSTROUTING -s 192.168.0.0/24 -o eth0 -j MASQUERADE 2>/dev/null || true
iptables -t nat -A POSTROUTING -s 192.168.0.0/24 -o eth0 -j MASQUERADE
ip -br addr show br0
echo "tap0 ready (owner: ${SUDO_USER:-$USER}), host side 192.168.0.1/24"
