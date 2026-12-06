#!/usr/bin/env python3
"""Restore owner/group/mode metadata in a Debian rootfs from cached .debs.

This is a recovery tool for the damage caused by recursively chowning a
live-build tree to the host user (``chown -R 1000:1000``).  A recursive chown
clears setuid/setgid bits, so tools such as sudo, passwd and su stop working.

The script replays the ownership and mode information embedded in .deb
archives, then fixes the few paths that are created by post-install scripts
(/etc/shadow, /etc/gshadow, /var/mail, /tmp, ...).

Usage:
    scripts/fix-rootfs-perms.py ROOTFS [DEB_DIR ...]

If no DEB_DIR is given, ``cache/packages.bootstrap`` is used for a rootfs that
lives at ``cache/bootstrap``.  The script only touches paths that exist in the
rootfs, so it is safe to run against a partially built tree.
"""

from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path


def parse_passwd(path: Path) -> tuple[dict[str, int], dict[str, int]]:
    users: dict[str, int] = {"root": 0}
    groups: dict[str, int] = {"root": 0}
    try:
        for line in path.read_text(errors="replace").splitlines():
            fields = line.split(":")
            if len(fields) >= 3 and fields[0] and not fields[0].startswith(("+", "-")):
                try:
                    users[fields[0]] = int(fields[2])
                except ValueError:
                    pass
    except OSError:
        pass
    return users, groups


def parse_group(path: Path, groups: dict[str, int]) -> dict[str, int]:
    try:
        for line in path.read_text(errors="replace").splitlines():
            fields = line.split(":")
            if len(fields) >= 3 and fields[0] and not fields[0].startswith(("+", "-")):
                try:
                    groups[fields[0]] = int(fields[2])
                except ValueError:
                    pass
    except OSError:
        pass
    return groups


def mode_from_string(value: str) -> int:
    """Convert a dpkg ``-rwsr-xr-x`` style mode to an integer."""
    perms = value[1:]
    mode = 0
    for index, char in enumerate(perms):
        bit = 1 << (8 - index)
        if char in "rwx":
            mode |= bit
        elif char == "s":
            mode |= bit | (0o4000 if index == 2 else 0o2000)
        elif char == "S":
            mode |= 0o4000 if index == 2 else 0o2000
        elif char == "t":
            mode |= bit | 0o1000
        elif char == "T":
            mode |= 0o1000
    return mode


def metadata_from_debs(deb_dirs: list[Path], users: dict[str, int], groups: dict[str, int]):
    """Return path -> (mode, uid, gid, is_symlink) from all .deb archives."""
    meta: dict[str, tuple[int, int, int, bool]] = {}
    for directory in deb_dirs:
        if not directory.is_dir():
            print(f"W: skipping missing cache directory {directory}", file=sys.stderr)
            continue
        for deb in sorted(directory.glob("*.deb")):
            try:
                output = subprocess.check_output(
                    ["dpkg-deb", "-c", str(deb)],
                    text=True,
                    errors="replace",
                )
            except (OSError, subprocess.CalledProcessError) as exc:
                print(f"W: cannot read {deb}: {exc}", file=sys.stderr)
                continue
            for line in output.splitlines():
                parts = line.split(None, 5)
                if len(parts) != 6:
                    continue
                raw_mode, owner, _size, _date, _time, path = parts
                if " -> " in path:
                    path = path.split(" -> ", 1)[0]
                if not path.startswith("./"):
                    continue
                rel = path[2:]
                if not rel:
                    continue
                user_name, _, group_name = owner.partition("/")
                uid = users.get(user_name, 0)
                gid = groups.get(group_name, 0)
                is_symlink = raw_mode.startswith("l")
                meta[rel] = (mode_from_string(raw_mode), uid, gid, is_symlink)
    return meta


def fix_special(root: Path, users: dict[str, int], groups: dict[str, int]) -> None:
    """Fix paths that are created by post-install scripts, not shipped in debs."""
    def chown(path: str, uid: int, gid: int) -> None:
        target = root / path
        if target.exists() or target.is_symlink():
            try:
                os.lchown(target, uid, gid)
            except OSError:
                pass

    def chmod(path: str, mode: int) -> None:
        target = root / path
        if target.exists() and not target.is_symlink():
            try:
                os.chmod(target, mode)
            except OSError:
                pass

    shadow_gid = groups.get("shadow", 42)
    mail_uid = users.get("mail", 8)
    mail_gid = groups.get("mail", 8)

    for path in ("etc/shadow", "etc/gshadow"):
        chown(path, 0, shadow_gid)
        chmod(path, 0o640)
    for path in ("tmp", "var/tmp"):
        chown(path, 0, 0)
        chmod(path, 0o1777)
    chown("root", 0, 0)
    chmod("root", 0o700)
    chown("var/mail", mail_uid, mail_gid)
    chmod("var/mail", 0o2775)
    # /var/spool/mail is normally a symlink to ../mail; do not chmod through it.
    spool_mail = root / "var/spool/mail"
    if spool_mail.is_dir() and not spool_mail.is_symlink():
        chown("var/spool/mail", mail_uid, mail_gid)
        chmod("var/spool/mail", 0o2775)
    for path in ("etc/sudoers",):
        if (root / path).exists():
            chown(path, 0, 0)
            chmod(path, 0o440)
    sudoers_d = root / "etc/sudoers.d"
    if sudoers_d.is_dir():
        chown("etc/sudoers.d", 0, 0)
        chmod("etc/sudoers.d", 0o755)
        for entry in sudoers_d.iterdir():
            if entry.is_file() and not entry.is_symlink():
                chown(str(entry.relative_to(root)), 0, 0)
                chmod(str(entry.relative_to(root)), 0o440)


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(sys.argv[1]).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    deb_dirs = [Path(p).resolve() for p in sys.argv[2:]]
    if not deb_dirs:
        default = Path(__file__).resolve().parent.parent / "cache/packages.bootstrap"
        deb_dirs = [default]

    users, groups = parse_passwd(root / "etc/passwd")
    groups = parse_group(root / "etc/group", groups)
    meta = metadata_from_debs(deb_dirs, users, groups)
    if not meta:
        print("error: no package metadata found", file=sys.stderr)
        return 1

    # Start from a clean, root-owned tree.  Package metadata then restores the
    # few files and directories that intentionally belong to other users.
    try:
        os.lchown(root, 0, 0)
    except OSError:
        pass
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        for name in filenames + dirnames:
            target = Path(dirpath) / name
            try:
                os.lchown(target, 0, 0)
            except OSError:
                pass

    applied = 0
    for rel, (mode, uid, gid, is_symlink) in meta.items():
        target = root / rel
        if not (target.exists() or target.is_symlink()):
            continue
        try:
            os.lchown(target, uid, gid)
            if not is_symlink and not target.is_symlink():
                os.chmod(target, mode)
            applied += 1
        except OSError as exc:
            print(f"W: {rel}: {exc}", file=sys.stderr)

    fix_special(root, users, groups)

    # Report anything still owned by a non-root uid, excluding paths whose
    # package metadata (or the post-install special cases) expect that owner.
    mail_uid = users.get("mail", 8)
    mail_gid = groups.get("mail", 8)
    expected_owners = {
        "var/mail": (mail_uid, mail_gid),
    }
    leftovers = 0
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames + dirnames:
            target = Path(dirpath) / name
            try:
                st = target.lstat()
            except OSError:
                continue
            if st.st_uid == 0:
                continue
            rel = str(target.relative_to(root))
            package_meta = meta.get(rel)
            if package_meta and (st.st_uid, st.st_gid) == package_meta[1:3]:
                continue
            if expected_owners.get(rel) == (st.st_uid, st.st_gid):
                continue
            leftovers += 1
            if leftovers <= 20:
                print(f"W: still non-root: {target.relative_to(root)} "
                      f"({st.st_uid}:{st.st_gid} {oct(st.st_mode & 0o7777)})",
                      file=sys.stderr)
    print(f"restored metadata for {applied} paths in {root}")
    if leftovers:
        print(f"W: {leftovers} paths still have a non-root owner", file=sys.stderr)
        return 1
    # Sanity-check a few setuid binaries when present.
    checks = {
        "usr/bin/su": 0o4755,
        "usr/bin/mount": 0o4755,
        "usr/bin/umount": 0o4755,
        "usr/bin/passwd": 0o4755,
        "usr/bin/newgrp": 0o4755,
        "usr/bin/chsh": 0o4755,
        "usr/bin/chfn": 0o4755,
        "usr/bin/gpasswd": 0o4755,
        "usr/bin/sudo": 0o4755,
    }
    bad = []
    for rel, expected in checks.items():
        target = root / rel
        if target.exists():
            actual = stat.S_IMODE(target.stat().st_mode)
            if actual != expected:
                bad.append(f"{rel}: {oct(actual)} != {oct(expected)}")
    if bad:
        print("error: setuid check failed:", file=sys.stderr)
        for item in bad:
            print("  " + item, file=sys.stderr)
        return 1
    print("setuid sanity check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
