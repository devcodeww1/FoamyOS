# Contributing to FoamyOS

Thanks for helping improve FoamyOS. This document explains how to set up a
development environment, where things live, how to test a change, and how to
submit it.

FoamyOS is an existing live Linux distribution. This project improves the
existing structure — it does not rewrite the distribution.

## Ground rules

- **Improve, don't rebuild.** The OS already works; make targeted changes.
- **Keep the architecture.** The live-build based pipeline
  (`auto/config` → `config/*` → `scripts/*` → `build.sh`) is the source of truth.
- **Don't break things that work.** A change is not done until it is documented
  and (where possible) booted in QEMU.
- **No unapproved risky changes.** Kernel/boot changes that alter the default
  boot path, the initramfs, or the kernel command line need explicit approval
  before they become defaults.

## Prerequisites

- **Debian 13 (trixie)** host, or
- **Docker** with a privileged daemon — the recommended path for building.

```sh
# Preferred: full Docker build
./scripts/build-iso.sh

# Or build the live-build stage manually inside build/Dockerfile
docker build -t foamyos-builder:debian13 build/
```

The host `lb` wrapper is missing zstd support on some systems; the Docker
builder (`build/Dockerfile`, image `foamyos-builder:debian13`) provides it.

## Getting the source

```sh
git clone <foamyos-repo-url>   # into a directory of your choice
cd <foamyos-checkout>
```

The Git root of this project is the parent directory of the source tree; the
source itself lives in the `foamyos/` directory.

## Build

See [BUILD.md](BUILD.md) for the complete, verified build instructions.

Quick start:

```sh
./scripts/build-iso.sh      # builds binary/ + ISO via Docker
./run.sh                     # boot the latest ISO in QEMU (legacy BIOS)
./scripts/test-iso-bios.sh  # boot in QEMU and capture a screenshot
```

## Test

- `./run.sh -i <iso> -p` — boot with persistence.
- `./scripts/test-iso-bios.sh [ISO] [WAIT_SECONDS] [SERIAL_LOG] [SCREENSHOT]`.
- `./scripts/view-qemu.py` — live VNC viewer while a QEMU boot is running.

Before proposing a change, boot the result in QEMU (legacy BIOS) and, where
relevant, on real hardware.

## Making changes

| Area | Location | Notes |
| --- | --- | --- |
| Packages | `config/package-lists/foamyos.list.chroot` | Explicit list; recommends disabled. |
| Hooks | `config/hooks/normal/*.hook.chroot` | Ordered by prefix number. |
| Branding | `branding/`, `config/hooks/normal/9507-foamyos-branding.hook.chroot` | Theme, GDM, Plymouth, OS identity. |
| Plymouth | `config/includes.chroot/usr/share/plymouth/themes/foamyos/`, `config/hooks/normal/9504-plymouth-theme.hook.chroot` | |
| Boot menu | `config/includes.binary/isolinux/live.cfg` | live / failsafe / persist / debug entries. |
| Performance / zram / sysctl | `config/hooks/normal/9514-zram.hook.chroot`, `config/hooks/normal/9515-performance.hook.chroot` | sysctl, zram, journald, I/O, CPU tune. |
| Kernel initramfs | `config/includes.chroot/etc/initramfs-tools/conf.d/99-foamyos.conf`, `9515` | `COMPRESS=zstd`, `RESUME=none`. |
| Persistence | `config/hooks/normal/9505-persistence.hook.chroot`, `chroot/usr/local/bin/setup-persistence` | `FOAMY-PERSIST` label. |
| Scripts | `scripts/` | Build/test/view helpers. |
| Live system tweaks (generated) | `chroot/` | Do not edit by hand; it is a build output. |

## Submitting a pull request

1. Branch from `main`.
2. Make a focused change; update docs in the same PR.
3. Keep the build green: run the QEMU boot test.
4. Add or update docs only for functionality that exists.
5. Open a PR with a clear description, risk level and rollback notes.

## Commit messages

Use imperative subject lines (< 50 chars) and a body explaining *why* when the
why is not obvious, e.g. `Add verbose live-debug boot menu entry`.
