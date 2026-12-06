# FoamyOS Build Instructions

## Overview

FoamyOS is a Debian 13 (`trixie`) based live distribution with:

- legacy BIOS boot only (ISOLINUX), hybrid ISO suitable for `dd` to USB
- full FoamyOS visual branding (wallpaper, GDM, boot menu, icon, Plymouth)
- GNOME Shell + FoamyOS dark GTK/shell/icon/cursor themes
- Fish shell and selected modern CLI tools
- live persistence via a `FOAMY-PERSIST` partition
- auto-login to the graphical desktop as `foamy`

The build is designed to run inside a privileged Docker container so the host
does not need `live-build` or root privileges.

## Method 1: Docker wrapper (recommended)

### Prerequisites

- Docker, with permission to run privileged containers
- ~10 GB free disk space
- Internet access for the first build (packages are cached afterwards)

### Build

```bash
cd "/home/micro-mic/Desktop/projects/[it_is_here]/code editor/foamyos"
./scripts/build-iso.sh
```

The script:

1. builds the `foamyos-builder:debian13` image from `build/Dockerfile`
2. runs `lb clean` (keeping the cached packages), `lb config` and `lb build`
   in the container
3. verifies that the new chroot and squashfs still have setuid
   `sudo`/`passwd`/`su`/`mount` binaries
4. normalizes Debian live-boot kernel/initrd paths to
   `binary/live/vmlinuz` and `binary/live/initrd.img`
5. regenerates the ISO and writes the checksum

Output:

```
foamyos-26.3-bios-amd64.iso        (target: under 2 GB)
foamyos-26.3-bios-amd64.iso.sha256
```

## Method 2: Manual live-build invocation

If the builder image already exists:

```bash
docker run --rm --privileged -v "$PWD":/build -w /build \
    foamyos-builder:debian13 bash -lc '
        set -e
        lb clean || true
        lb config
        lb build
        for f in binary/live/vmlinuz-* binary/live/vmlinuz; do
            [ -e "$f" ] && ln -f "$f" binary/live/vmlinuz || true
        done
        for f in binary/live/initrd.img-* binary/live/initrd.img; do
            [ -e "$f" ] && ln -f "$f" binary/live/initrd.img || true
        done
        rm -f .build/binary_iso .build/binary_checksums .build/binary_zsync
        lb binary_iso
        # Hand back only the top-level generated directories. Never use
        # "chown -R" on the tree: it clears setuid/setgid bits and breaks
        # sudo, passwd and su inside the image.
        for d in binary chroot .build cache; do
            [ -e "$d" ] && chown 1000:1000 "$d" || true
        done
        chown 1000:1000 *.iso 2>/dev/null || true
    '
```

Then rename the hybrid image:

```bash
mv live-image-amd64.hybrid.iso foamyos-26.3-bios-amd64.iso
sha256sum foamyos-26.3-bios-amd64.iso | tee foamyos-26.3-bios-amd64.iso.sha256
```

If a previous build was damaged by a recursive `chown`, repair the cached
bootstrap tree before rebuilding:

```bash
docker run --rm -v "$PWD":/build -w /build foamyos-builder:debian13 \
    python3 scripts/fix-rootfs-perms.py cache/bootstrap cache/packages.bootstrap
```

## Project structure

```
foamyos/
├── auto/config                       # live-build configuration
├── build/Dockerfile                  # Debian 13 builder image
├── config/
│   ├── package-lists/
│   │   ├── foamyos.list.chroot       # main package selection
│   │   ├── live.list.chroot          # live-boot/live-config packages
│   │   └── isolinux.list.binary      # BIOS bootloader packages
│   ├── hooks/
│   │   └── normal/
│   │       ├── 9501-gdm-autologin.hook.chroot
│   │       ├── 9502-shell-config.hook.chroot
│   │       ├── 9503-catppuccin-theme.hook.chroot
│   │       ├── 9504-plymouth-theme.hook.chroot
│   │       ├── 9505-persistence.hook.chroot
│   │       ├── 9506-additional-packages.hook.chroot
│   │       ├── 9507-foamyos-branding.hook.chroot
│   │       ├── 9508-foamyos-tools.hook.chroot
│   │       ├── 9509-locale.hook.chroot
│   │       └── 9599-trim.hook.chroot
│   ├── includes.chroot/               # themes, wallpapers, Plymouth, dconf
│   ├── includes.binary/isolinux/      # branded BIOS boot menu
│   └── bootloaders/                   # ISOLINUX/syslinux components
├── scripts/
│   ├── build-iso.sh
│   ├── test-iso-bios.sh
│   ├── view-qemu.py
│   ├── make-shell-theme.py
│   ├── recolor-gtk-theme.py
│   ├── recolor-icon-assets.py
│   └── rebuild-cursor-binaries.py
├── branding/
└── README.md
```

## How the key pieces work

> Debian live-build only executes hooks found in `config/hooks/normal/` and
> `config/hooks/live/`. All FoamyOS hooks therefore live in
> `config/hooks/normal/` with `95xx` numbers so they run after Debian's own
> normal hooks.


### Boot chain

`auto/config` selects `--bootloaders syslinux`, `--binary-images iso-hybrid`,
FAT32 binary filesystem and the Debian `live-boot` initramfs. The kernel and
initrd are installed under `/live/`; the ISOLINUX menu in
`config/includes.binary/isolinux/live.cfg` boots them with:

```
boot=live components quiet splash username=foamy hostname=foamyos ...
```

There is no UEFI bootloader and no installer; this is a legacy-BIOS live
image.

### User and auto-login

`config/hooks/normal/9501-gdm-autologin.hook.chroot` creates the `foamy` user, sets
passwords, grants passwordless sudo and configures GDM auto-login.
`config/hooks/normal/9507-foamyos-branding.hook.chroot` also writes
`/etc/gdm3/custom.conf`.

### Branding

`03-catppuccin-theme.hook.chroot` installs themes that are vendored in
`config/includes.chroot`, so no network access is required in the chroot.
`07-foamyos-branding.hook.chroot` applies:

- wallpaper and login background through dconf
- GTK/icon/cursor theme defaults
- GDM banner, logo and auto-login
- FoamyOS `/etc/os-release`, `/etc/lsb-release`, hostname and issue files
- Plymouth theme alternative
- a final `update-initramfs` so branding is baked into the initrd

The GNOME Shell stylesheet is served from
`/usr/share/gnome-shell/gnome-shell-theme.gresource`, which is replaced with
the FoamyOS-recolored gresource from `config/includes.chroot`.

`scripts/make-shell-theme.py` can regenerate a recolored gresource from an
existing one:

```bash
scripts/make-shell-theme.py /usr/share/gnome-shell/gnome-shell-theme.gresource /tmp/foamy-shell
```

### Persistence

`05-persistence.hook.chroot` installs `/usr/local/bin/setup-persistence`, which
creates an ext4 partition labeled `FOAMY-PERSIST` containing:

```
/ union
```

The boot menu includes a persistence entry. You can also add the kernel
arguments manually:

```
persistence persistence-label=FOAMY-PERSIST
```

### Size trimming

`99-trim.hook.chroot` removes package caches, documentation, translations
other than English, large CJK font blobs, stock wallpapers and unused
server/exotic firmware before the squashfs is created.

## Testing

### QEMU legacy-BIOS boot

```bash
./scripts/test-iso-bios.sh foamyos-26.3-bios-amd64.iso 720
```

The screenshot is written to `build/qemu-bios.ppm`; the serial log to
`build/qemu-bios.log`.

### Live viewer

The test script starts QEMU's VNC server on `127.0.0.1:5901`. In another
terminal:

```bash
python3 scripts/view-qemu.py
```

Useful options:

```bash
python3 scripts/view-qemu.py --scale 2
python3 scripts/view-qemu.py --snapshot boot.png
```

Set `KEEP_QEMU=1` when running the test script to keep the VM alive after the
screenshot.

### Manual QEMU

```bash
qemu-system-x86_64 -machine pc -smp 2 -m 4096 \
    -boot d -cdrom foamyos-26.3-bios-amd64.iso \
    -vga std -vnc 127.0.0.1:1
```

## Writing to USB

> **Warning:** this erases the target device. Check `lsblk` carefully.

```bash
sudo umount /dev/sdX* 2>/dev/null || true
sudo dd if=foamyos-26.3-bios-amd64.iso of=/dev/sdX bs=4M status=progress conv=fsync
sudo sync
sudo blockdev --rereadpt /dev/sdX
sha256sum /dev/sdX
```

Compare the read-back hash with `foamyos-26.3-bios-amd64.iso.sha256`.

## Troubleshooting

### Package not available after editing the package list

live-build caches the generated package list. Clear the stage files:

```bash
rm -f .build/chroot_package-lists.install .build/chroot_install-packages.install
```

Then rerun `lb build`.

### Stale chroot or configuration

```bash
docker run --rm --privileged -v "$PWD":/build -w /build \
    foamyos-builder:debian13 bash -lc 'lb clean --purge; lb config; lb build'
```

### GNOME boots to a black screen or fails to start GDM

Check the serial log (`build/qemu-bios.log`) and, inside the live session:

```bash
systemctl status gdm3
journalctl -u gdm3 -b
systemctl get-default
```

`nomodeset` from the safe-graphics boot entry can help isolate GPU driver
problems.

### Persistence is not detected

```bash
sudo blkid | grep FOAMY-PERSIST
cat /mnt/persist/persistence.conf   # should contain: / union
dmesg | grep -i persist
```

## Verification checklist

- [ ] ISO builds without errors and is under ~2 GB
- [ ] ISO boots in QEMU with legacy BIOS
- [ ] ISOLINUX menu appears with FoamyOS branding
- [ ] Boot reaches GNOME and auto-logs in as `foamy`
- [ ] Wallpaper, GTK theme, icons, cursors and shell theme are branded
- [ ] GDM banner/logo and OS identity show FoamyOS
- [ ] Fish shell starts without missing-command errors
- [ ] Plymouth splash appears during boot
- [ ] Persistence entry boots and retains changes after reboot
- [ ] ISO writes to USB and boots on real hardware in Legacy/CSM mode

## License

MIT License.
