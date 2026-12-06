# FoamyOS

A custom live Linux distribution built on **Debian 13 (trixie)** with a
dark FoamyOS GNOME desktop and full FoamyOS visual branding.

## What you get

- **Legacy BIOS boot only** via ISOLINUX, in a hybrid ISO that can be written
  directly to a USB stick with `dd`
- **Full FoamyOS identity**: wallpaper, GDM login, Plymouth splash, boot-menu
  splash, application icon, hostname and OS name
- **GNOME Shell** with a FoamyOS-recolored shell theme, dark GTK theme and
  matching icons and cursors
- **A deliberately small app set**: Files, Terminal, Text Editor, Archive
  Manager, Document Viewer, Image Viewer, Calculator and Firefox. LibreOffice,
  Evolution, Shotwell, GNOME Maps/Weather/Calendar and the other tasksel extras
  are not installed.
- **Fish shell** and a small set of modern CLI tools (`lsd`, `bat`, `ripgrep`,
  `fd`, `zoxide`, `fzf`, `btop`, `neovim`)
- **Auto-login** to the graphical desktop as user `foamy`
- **Live persistence** support via a `FOAMY-PERSIST` partition
- **Real-hardware firmware**: Debian firmware packages, Intel/AMD microcode,
  Mesa graphics drivers and VA-API
- Target ISO size **under 2 GB**

Starship, Fastfetch, Brave, Snap and Flatpak are intentionally **not**
installed.

## Quick start

### Prerequisites

- Docker (the build uses a privileged container, so no host `sudo` is needed)
- About 10 GB of free disk space
- Internet access for the first build

### Build

```bash
./scripts/build-iso.sh
```

The script builds the `foamyos-builder:debian13` image, runs
`lb clean` (which keeps the cached packages), `lb config` and `lb build`,
verifies that `sudo`/`passwd`/`su` still have their setuid bits, normalizes the
Debian live-boot kernel/initrd paths to `/live/vmlinuz` and
`/live/initrd.img`, and writes:

```
foamyos-26.3-bios-amd64.iso
foamyos-26.3-bios-amd64.iso.sha256
```

A clean build usually takes 20–40 minutes. Incremental builds reuse the
live-build cache and are much faster. The first build downloads the Debian
package index and packages.

### Test in QEMU (legacy BIOS)

```bash
./scripts/test-iso-bios.sh foamyos-26.3-bios-amd64.iso 720
```

The screenshot is written to `build/qemu-bios.ppm`, and the serial console log
to `build/qemu-bios.log`. Software emulation without `/dev/kvm` is slow, so
give it several minutes.

To watch the boot live, start the test and, in another terminal, run:

```bash
python3 scripts/view-qemu.py
```

The test script exposes QEMU's built-in VNC server on `127.0.0.1:5901`.
Set `KEEP_QEMU=1` to leave the machine running after the screenshot.

## Default credentials

| Account | Password |
| ------- | -------- |
| `foamy` | `foamy` |
| `root`  | `foamy`  |

The live user has passwordless `sudo`.

## Project layout

```
foamyos/
├── auto/config                    # live-build configuration (Debian trixie)
├── build/Dockerfile               # privileged Debian 13 builder image
├── config/
│   ├── package-lists/             # package selection
│   ├── hooks/                     # chroot customization hooks
│   ├── includes.chroot/           # themes, wallpaper, Plymouth, brand assets
│   ├── includes.binary/isolinux/  # branded BIOS boot menu
│   └── bootloaders/               # ISOLINUX/syslinux bootloader files
├── scripts/
│   ├── build-iso.sh               # full Docker build wrapper
│   ├── test-iso-bios.sh           # QEMU legacy-BIOS boot test
│   ├── view-qemu.py               # live VNC viewer for QEMU tests
│   ├── make-shell-theme.py        # recolor a GNOME shell gresource
│   ├── recolor-gtk-theme.py       # recolor the vendored GTK theme
│   ├── recolor-icon-assets.py     # recolor cursors and the icon theme
│   └── rebuild-cursor-binaries.py # re-render Xcursor binaries from SVGs
├── branding/                      # wallpaper/icon/logo source assets
├── docs/                          # kernel/boot audit and design notes
└── README.md
```

## Kernel and boot

FoamyOS uses the Debian 13 LTS kernel (`linux-image-amd64`, currently
`6.12.118+deb13-amd64`) and boots through legacy-BIOS ISOLINUX. UEFI and Secure
Boot are not supported. The menu is defined in
`config/includes.binary/isolinux/live.cfg` and offers a normal boot, safe
graphics (`nomodeset`) and persistence. `timeout 30` in `isolinux.cfg` is
syslinux tenths of a second, so the menu waits 3 seconds.

Boot-time tuning lives in two additive hooks:

- `config/hooks/normal/9514-zram.hook.chroot` verifies the zram generator.
  `systemd-zram-generator` is a systemd *generator*, not a service, so there is
  nothing to `systemctl enable`.
- `config/hooks/normal/9515-performance.hook.chroot` writes sysctl, journald,
  coredump, zram, I/O-scheduler and CPU-tuning drop-ins, and masks units that
  only make sense on a long-running installed system.

`config/includes.chroot/etc/initramfs-tools/conf.d/99-foamyos.conf` sets
`COMPRESS=zstd` and `RESUME=none`; `config/common` also controls initramfs
compression, so keep the two in sync.

See [`docs/KERNEL_BOOT_AUDIT.md`](docs/KERNEL_BOOT_AUDIT.md) for the full audit,
findings (KB-01…KB-19), risk-rated proposals, and the boot-test plan. No ISO was
rebuilt for that audit: the `foamyos-26.3` ISO predates the 9514/9515 hooks and
therefore does not contain the zram/performance tuning yet.

### Kernel/boot rollback

The audit changes are text-only. Restore
`config/hooks/normal/9514-zram.hook.chroot.bak-2026-12-06` to undo the zram
hook fix. To roll back a future kernel/boot experiment, keep the previous ISO
and its `.sha256` next to the new one and re-flash the known-good image; a live
ISO never modifies an installed system.

## Documentation

- [README.md](README.md) — this file
- [BUILD.md](BUILD.md) — build process and commands
- [BUILD_INSTRUCTIONS.md](BUILD_INSTRUCTIONS.md) — detailed build instructions
- [BUILD_COMMANDS.txt](BUILD_COMMANDS.txt) — quick build command reference
- [ARCHITECTURE.md](ARCHITECTURE.md) — system architecture
- [DEVELOPMENT.md](DEVELOPMENT.md) — development workflow, debugging and testing
- [CONTRIBUTING.md](CONTRIBUTING.md) — how to contribute
- [docs/KERNEL_BOOT_AUDIT.md](docs/KERNEL_BOOT_AUDIT.md) — kernel & boot audit

## Customization

### Packages

Edit `config/package-lists/foamyos.list.chroot`. This is the main lever for
ISO size and hardware support. APT recommends are intentionally disabled in
`auto/config` and `config/common`, so optional apps cannot quietly pull
LibreOffice or Evolution back in; add anything you need explicitly. Keep an
eye on the final squashfs size when adding large applications.

### Branding hook

`config/hooks/normal/9507-foamyos-branding.hook.chroot` applies the wallpaper, dconf
defaults, GDM configuration, OS identity, Plymouth theme and initramfs
rebuild.

### Boot menu

Edit `config/includes.binary/isolinux/live.cfg`. The menu has entries for a
normal live boot, safe graphics (`nomodeset`), a verbose/debug boot
(`live-debug`) and persistence. The persistence
entry passes `persistence persistence-label=FOAMY-PERSIST
persistence-storage=filesystem persistence-method=overlay` to live-boot; the
`live-debug` entry drops `quiet`/`splash` and raises `loglevel` to `7` for
boot diagnostics.

### Branding assets

`logo.txt` is the terminal/boot wordmark (also used by fastfetch). `applogo.txt`
is the source for the square application icon, GDM logo and the logo shown in
Settings → About. Wallpapers are copied from `wallpapers/` to
`/usr/share/backgrounds/foamyos/` and registered in the GNOME background
catalogue. Regenerate the assets with:

```bash
python3 branding/generate_assets.py
```

The vendored GTK theme is recolored to the FoamyOS palette with:

```bash
python3 scripts/recolor-gtk-theme.py
```

The vendored icon theme and cursor SVGs use the same palette. Recolor them
and then rebuild the Xcursor binaries (GNOME reads the compiled files, not the
SVGs):

```bash
python3 scripts/recolor-icon-assets.py
python3 scripts/rebuild-cursor-binaries.py
```

### Plymouth

The active theme lives in
`config/includes.chroot/usr/share/plymouth/themes/foamyos/` and is mirrored in
`plymouth/`. Regenerate its background, progress bar and twelve pre-rendered
spinner frames with:

```bash
python3 scripts/make-plymouth-assets.py
```

## Persistence

The ISO includes a `setup-persistence` helper. Boot the live system, then:

```bash
sudo setup-persistence /dev/sdX
```

This creates an ext4 partition labelled `FOAMY-PERSIST` with a
`persistence.conf` file containing `/ union`, so changes under `/` survive a
reboot. Existing partitions are not resized or erased. If a labelled partition
already exists, the helper only refreshes `persistence.conf`:

```bash
sudo setup-persistence /dev/sdb1   # repair an existing FOAMY-PERSIST partition
```

Reboot and choose **Start FoamyOS (persistence)** in the boot menu, or add the
kernel arguments:

```
persistence persistence-label=FOAMY-PERSIST persistence-storage=filesystem persistence-method=overlay
```

## Writing to a USB stick (legacy BIOS)

> **Warning:** this destroys everything on the target device. Confirm the
> device name with `lsblk` first.

```bash
sudo umount /dev/sdX* 2>/dev/null || true
sudo dd if=foamyos-26.3-bios-amd64.iso of=/dev/sdX bs=4M status=progress conv=fsync
sudo sync
sudo blockdev --rereadpt /dev/sdX
sha256sum /dev/sdX   # compare with the .sha256 file
```

Boot the target machine, open the firmware boot menu (F12/F8/Esc depending on
the vendor) and select the USB device in **Legacy/CSM** mode. UEFI boot is not
supported by this image.

## Troubleshooting

### Build fails while installing packages

Live-build caches the generated package list in
`chroot/root/packages.chroot`. If you changed
`config/package-lists/foamyos.list.chroot`, clear the stage stamps so the list
is regenerated:

```bash
rm -f .build/chroot_package-lists.install .build/chroot_install-packages.install
```

For a completely clean build:

```bash
docker run --rm --privileged -v "$PWD":/build -w /build \
    foamyos-builder:debian13 bash -c 'lb clean --purge; lb config; lb build'
```

### QEMU is very slow

Without `/dev/kvm`, QEMU uses software emulation. Increase the wait time or
run the test on a host with virtualization enabled.

### Persistence is not detected

1. Check the label: `sudo blkid | grep FOAMY-PERSIST`
2. Confirm `persistence.conf` contains `/ union`
3. Boot with the **persistence** menu entry, or pass
   `persistence persistence-label=FOAMY-PERSIST persistence-storage=filesystem
   persistence-method=overlay` on the kernel command line
4. Check the boot log: `dmesg | grep -i persist`

## License

MIT License.
