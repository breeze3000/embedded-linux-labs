# Embedded Linux 实验镜像：与 logs/ 中的真实执行环境对齐（Ubuntu 22.04 + QEMU 6.x + musl 交叉工具链依赖）
FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive
ENV LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    TZ=Asia/Shanghai

# 依赖包按用途分组：构建基础、源码获取、镜像与文件系统工具、QEMU 与调试、网络实验
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential bc flex bison libncurses-dev libssl-dev libelf-dev \
      autoconf automake libtool-bin pkg-config gawk gettext texinfo help2man gperf \
      wget curl ca-certificates git xz-utils bzip2 zip unzip cpio rsync \
      file patch diffutils bsdmainutils graphviz less vim sudo kmod \
      qemu-system-arm qemu-user gdb-multiarch gdbserver \
      nfs-kernel-server nfs-common rpcbind tftpd-hpa tftp-hpa \
      squashfs-tools dosfstools mtools e2fsprogs fdisk parted util-linux \
      iproute2 net-tools iptables iputils-ping tcpdump \
      python3 python3-dev python3-pip \
    && rm -rf /var/lib/apt/lists/*

# 与 logs/ 一致的绝对路径约定：脚本的 BASE 自动推导，工具链默认位于 $HOME/x-tools
ENV HOME=/home/user \
    REPO=/home/user/embedded-linux-labs \
    TOOLCHAIN=/home/user/x-tools/arm-training-linux-musleabihf \
    TFTPROOT=/srv/tftp
ENV PATH=${TOOLCHAIN}/bin:${PATH}

RUN mkdir -p /home/user/embedded-linux-labs /srv/tftp && chmod 1777 /srv/tftp
WORKDIR /home/user/embedded-linux-labs
CMD ["/bin/bash"]
