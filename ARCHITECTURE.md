# FoamyOS Architecture

This document describes the FoamyOS system architecture and the repository
layout that implements it.

## Overview

FoamyOS is a Debian live distribution (currently Debian 13 "trixie") with a
GNOME desktop, FoamyOS visual identity and live persistence. It is assembled
with Debian **live-build**, booted through legacy BIOS **ISOLINUX**, and runs
systemd.

## Build pipeline

```
scripts/build-iso.sh / build/Dockerfile
        -> docker run --privileged ... live-build (Debian 13)
            -> lb clean; lb config; lb build
                -> debootstrap + hooks (config/hooks/normal/*)
                -> kernel (linux-image-amd64) + initramfs (initramfs-tools)
                -> squashfs (zstd) -> ISO (xz) -> binary/ + ISO
```

Source inputs:

- `auto/config`, `config/common`, `config/binary`, `config/apt`, `config/packages*`,
  `config/hooks/*`, `config/includes*`, `config/bootloaders/*`, `config/package-lists/*`,
  `config/preseed`, `config/rootfs`, `config/templates`, `config/fastfetch.jsonc`.
- Build wrapper: `scripts/build-iso.sh`, `build/Dockerfile` (image `foamyos-builder:debian13`).

Generated (do not edit by hand):

- `chroot/` — the built target root filesystem.
- `binary/` — binary stage outputs (ISO, kernel/initrd).
- `build/` — build logs, QEMU artifacts.
- `cache/` — live-build caches.
- `iso/` — standalone ISOs.

## Runtime boot chain

```
BIOS firmware
  -> ISOLINUX (config/includes.binary/isolinux/*, config/bootloaders/isolinux/*)
  -> /live/vmlinuz + /live/initrd.img (live-boot)
  -> live initramfs: find live media, mount squashfs, overlay tmpfs / persistence
  -> switch_root / systemd
  -> graphical.target -> gdm3 (autologin user "foamy")
```

Boot menu entries (`config/includes.binary/isolinux/live.cfg`):

- `live` — default desktop boot (quiet/splash; zswap disabled; nowatchdog; noresume).
- `live-failsafe` — `nomodeset` safe graphics.
- `live-persist` — `persistence` + `FOAMY-PERSIST` overlay.
- `live-debug` — verbose boot (`loglevel=7`, `systemd.log_level=debug`, no Plymouth).

## Component map

| Concern | Source |
| --- | --- |
| Bootloader / menu | `config/includes.binary/isolinux/`, `config/bootloaders/isolinux/` |
| Kernel + initramfs | `config/package-lists/foamyos.list.chroot`, `chroot/boot/config-*`, `config/includes.chroot/etc/initramfs-tools/conf.d/99-foamyos.conf` |
| Boot parameters | `auto/config`, `config/binary`, `config/includes.binary/isolinux/live.cfg` (kept in sync) |
| Swap / performance | `config/hooks/normal/9514-zram.hook.chroot`, `9515-performance.hook.chroot`, `config/common` |
| Storage / persistence | `config/hooks/normal/9505-persistence.hook.chroot`, `chroot/usr/local/bin/setup-persistence` |
| Branding / desktop identity | `config/hooks/normal/9507-foamyos-branding.hook.chroot`, `branding/`, `scripts/make-*.py`, `config/includes.chroot/usr/share/...` |
| Plymouth | `config/hooks/normal/9504-plymouth-theme.hook.chroot`, `config/includes.chroot/usr/share/plymouth/themes/foamys/` |
| User skeleton / defaults | `skel/`, `config/includes.chroot/etc/skel/...` |
| Hardware / firmware | `config/package-lists/foamyos.list.chroot` (firmware-linux + Wi-Fi firmware + microcode) |
| Tests | `scripts/test-iso-bios.sh`, `run.sh`, `scripts/view-qemu.py` |
| Documentation | `README.md`, `BUILD.md`, `BUILD_INSTRUCTIONS.md`, `BUILD_COMMANDS.txt`, `docs/KERNEL_BOOT_AUDIT.md` |

### Hook map (config/hooks/normal)

- `1000`–`8110` — live-build stock hooks (mtab, locales, apt cache, dracut, …).
- `9000`–`9010` — cache/icon cleanup.
- `9501`–`9513` — FoamyOS layer: GDM autologin, shell config, theme, Plymouth,
  persistence, packages, branding, tools, locale, wifi, apt, installer tour,
  trim apps.
- `9514`, `9515` — zram, performance tuning.
- `9599` — trim (doc/firmware/locale/caches).

## Data assets

- Source assets: `branding/`, `wallpapers/`, `plymouth/`, `skel/`.
- Generated theme assets: `scripts/make-*.py` → consumed by hooks / includes.
- Runtime user home: `skel/` (GNOME defaults, starship, fish, lsd, btop, …).

## Key runtime decisions

- Live root is an overlay (tmpfs over squashfs, or persistent partition).
- Swap: zram (zstd) via systemd-zram-generator; `vm.swappiness=100`.
- Journal: volatile, `RuntimeMaxUse=64M`; coredumps disabled.
- Watchdogs: `nowatchdog` + `RuntimeWatchdogSec=0`.
- Scheduling: `CONFIG_PREEMPT_DYNAMIC`, `CONFIG_HZ=250`, `SCHED_MC/SMT`.

See also `docs/KERNEL_BOOT_AUDIT.md` for the kernel/boot audit and findings.
