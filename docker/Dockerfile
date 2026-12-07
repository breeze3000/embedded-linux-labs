# Embedded Linux 瀹為獙闀滃儚锛氫笌 logs/ 涓湡瀹炴墽琛岀幆澧冨榻愶紙Ubuntu 22.04 + QEMU 6.x + musl 浜ゅ弶閾炬瀯寤轰緷璧栵級
FROM ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive
ENV LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    TZ=Asia/Shanghai

# 鍖呭垎缁勶紙璇﹁涓嬫柟璇存槑锛夛紝鍗曞眰瀹夎鍚庢竻鐞?apt 缂撳瓨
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

# 涓?logs/ 涓€鑷寸殑缁濆璺緞绾﹀畾锛堣剼鏈?BASE 鑷姩鎺ㄥ锛屽伐鍏烽摼榛樿鍦?$HOME/x-tools锛?ENV HOME=/home/user \
    REPO=/home/user/embedded-linux-labs \
    TOOLCHAIN=/home/user/x-tools/arm-training-linux-musleabihf \
    TFTPROOT=/srv/tftp
ENV PATH=${TOOLCHAIN}/bin:${PATH}

RUN mkdir -p /home/user/embedded-linux-labs /srv/tftp && chmod 1777 /srv/tftp
WORKDIR /home/user/embedded-linux-labs
CMD ["/bin/bash"]
