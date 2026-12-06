#!/bin/bash
# Build the FoamyOS Debian live ISO reproducibly.
#
# Debian live-boot places kernel/initrd in /live as vmlinuz and initrd.img
# (or versioned names depending on config). We normalize to /live/vmlinuz and
# /live/initrd.img so our ISOLINUX menu is stable.

set -euo pipefail

cd "$(dirname "$0")/.."

IMAGE=foamyos-builder:debian13
OUT=foamyos-26.3-bios-amd64.iso
HOST_UID=$(id -u)
HOST_GID=$(id -g)

# Never chown the build tree recursively: that clears setuid/setgid bits and
# breaks sudo, passwd, su and every other privileged helper in the image.
# Only the top-level generated directories and the final ISO are handed back
# to the invoking user. Contents (including setuid binaries) keep their
# package-installed ownership and modes.
in_builder() {
    local script="$1"
    docker run --rm --privileged \
        -e HOST_UID="$HOST_UID" -e HOST_GID="$HOST_GID" \
        -e BUILD_SCRIPT="$script" \
        -v "$PWD":/build -w /build "$IMAGE" \
        bash -lc 'set -e; eval "$BUILD_SCRIPT"; for d in binary chroot .build cache; do [ -e "/build/$d" ] && chown "$HOST_UID:$HOST_GID" "/build/$d" || true; done'
}

echo "==> Building container image"
docker build -t "$IMAGE" build/

echo "==> Running live-build (Debian 13)"
in_builder '
set -e
# live-build restores cache/bootstrap with "cp -a", so a cache that was
# damaged by an earlier recursive chown would poison the new chroot. Detect
# the damage by checking a known setuid binary; only then replay ownership
# and mode metadata from the cached .debs.
if [ -e cache/bootstrap/usr/bin/su ] && \
   [ "$(stat -c "%u %a" cache/bootstrap/usr/bin/su)" != "0 4755" ]; then
    echo "==> Repairing cache/bootstrap ownership and setuid bits"
    python3 scripts/fix-rootfs-perms.py cache/bootstrap cache/packages.bootstrap
fi
# Keep the package cache (do not use --purge); remove the old chroot so the
# next build starts from a clean, root-owned tree.
lb clean
lb config
lb build
'

echo "==> Verifying setuid binaries in the new chroot"
in_builder '
set -e
for f in usr/bin/sudo usr/bin/passwd usr/bin/su usr/bin/mount usr/bin/umount; do
    [ -e "chroot/$f" ] || continue
    mode=$(stat -c %a "chroot/$f")
    owner=$(stat -c %u "chroot/$f")
    if [ "$mode" != "4755" ] || [ "$owner" != "0" ]; then
        echo "ERROR: chroot/$f is mode $mode owner $owner (expected 4755 root)" >&2
        exit 1
    fi
done
echo "setuid check passed"
'

echo "==> Normalizing live kernel/initrd names and rebuilding ISO"
in_builder '
set -e
for f in binary/live/vmlinuz-* binary/live/vmlinuz; do [ -e "$f" ] && ln -f "$f" binary/live/vmlinuz || true; done
for f in binary/live/initrd.img-* binary/live/initrd.img; do [ -e "$f" ] && ln -f "$f" binary/live/initrd.img || true; done
# Catch a damaged squashfs before it is published.
if [ -e binary/live/filesystem.squashfs ]; then
    sudo_mode=$(unsquashfs -ll binary/live/filesystem.squashfs | awk "\$NF ~ /usr\/bin\/sudo$/ {print \$1; exit}")
    case "$sudo_mode" in
        -rws*) : ;;
        *) echo "ERROR: sudo is not setuid in filesystem.squashfs ($sudo_mode)" >&2; exit 1 ;;
    esac
fi
rm -f .build/binary_iso .build/binary_checksums .build/binary_zsync
lb binary_iso
'

echo "==> Finalizing ISO"
# live-build output name varies; pick the newest hybrid iso
ISO=$(ls -t *.hybrid.iso live-image-amd64.hybrid.iso 2>/dev/null | head -n1 || true)
if [ -z "$ISO" ]; then ISO=$(ls -t *.iso 2>/dev/null | head -n1 || true); fi
[ -n "$ISO" ] || { echo "No ISO produced" >&2; exit 1; }
mv -f "$ISO" "$OUT"
rm -f *.zsync *.zsync.xz 2>/dev/null || true
sha256sum "$OUT" | tee "$OUT.sha256"
# Hand only the published artifacts to the invoking user.
docker run --rm -v "$PWD":/build -w /build "$IMAGE" \
    chown "$HOST_UID:$HOST_GID" "/build/$OUT" "/build/$OUT.sha256" || true
ls -lh "$OUT"
