#!/bin/bash
set -u
iptables -t nat -D POSTROUTING -s 192.168.0.0/24 -o eth0 -j MASQUERADE 2>/dev/null || true
ip link del tap0 2>/dev/null || true
ip link del br0  2>/dev/null || true
echo "lab bridge/tap removed"
