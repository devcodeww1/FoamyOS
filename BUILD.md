# FoamyOS Build

This document describes the build process of FoamyOS and how to run it.

Authoritative sources: `auto/config`, `config/common`, `config/binary`, and the
hooks in `config/hooks/`. This file documents commands that exist and have been
run.

## Prerequisites

- **Debian 13 (trixie)** host, or
- **Docker** with a **privileged** daemon.

The recommended build path uses Docker.

## Build commands

### 1. Full build (recommended)

```sh
./scripts/build-iso.sh
```

This performs:

```sh
docker build -t foamyos-builder:debian13 build/
docker run --rm --privileged \
    -e HOST_UID=<uid> -e HOST_GID=<gid> -e BUILD_SCRIPT=<script> \
    -v "$PWD":/build -w /build foamyos-builder:debian13 bash -lc '<script>'
```

The wrapper runs the live-build sequence (cache ownership repair, `lb clean`,
`lb config`, `lb build`, setuid verification, ISO assembly).

### 2. Build manually inside the builder image

```sh
docker run --rm --privileged -v "$PWD":/build -w /build foamyos-builder:debian13 bash -lc '
set -e
lb clean
lb config
lb build
'
```

### 3. Host build (Debian 13 only)

Follow the manual steps in [`BUILD_INSTRUCTIONS.md`](BUILD_INSTRUCTIONS.md)
("Method 2: Manual live-build invocation").

## Outputs

- Live ISO: `foamyos-26.3-bios-amd64.iso` (binary stage output lives under `binary/`).
- Target root filesystem: `chroot/` (generated — do not edit by hand).
- Logs: `build/*.log`.

## Caching and setuid handling

`scripts/build-iso.sh` never chowns the tree recursively (that would clear
setuid bits). Only the top-level generated directories are handed back to the
host user, and `scripts/fix-rootfs-perms.py` repairs cached ownership when
needed.

## Testing after a build

```sh
./run.sh
./scripts/test-iso-bios.sh
```

See [DEVELOPMENT.md](DEVELOPMENT.md) for the full test workflow.

## Troubleshooting

- `Faq`: the host `lb` wrapper may lack zstd support; use the Docker builder.
- Stale chroot / configuration: run `lb clean` and rebuild, or follow
  [`BUILD_INSTRUCTIONS.md`](BUILD_INSTRUCTIONS.md) troubleshooting.
- Boot failures: use the `live-debug` boot entry and capture serial logs via
  `./scripts/test-iso-bios.sh` / `./run.sh`.

See also [`BUILD_INSTRUCTIONS.md`](BUILD_INSTRUCTIONS.md) (detailed,
verified) and [`BUILD_COMMANDS.txt`](BUILD_COMMANDS.txt).
