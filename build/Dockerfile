FROM debian:13

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        live-build \
        debootstrap \
        initramfs-tools-core \
        zstd \
        xz-utils \
        bzip2 \
        lz4 \
        lzop \
        squashfs-tools \
        xorriso \
        isolinux \
        syslinux \
        syslinux-common \
        syslinux-utils \
        mtools \
        dosfstools \
        curl \
        wget \
        git \
        rsync \
        ca-certificates \
        gnupg \
        apt-utils \
        dbus-x11 \
        librsvg2-bin \
        fakeroot \
        file \
        python3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
