#!/usr/bin/env python3
"""Rebuild the Catppuccin cursor binaries from the recolored scalable SVGs.

GNOME loads the compiled Xcursor files in ``cursors/``, not the SVGs in
``cursors_scalable/``. After recoloring the SVGs this script re-renders every
frame at the original sizes and hotspots so the visible cursor matches the
FoamyOS palette.

Requires ``xcursorgen``, PyGObject, librsvg and python3-cairo. Run from the
repository root after ``scripts/recolor-icon-assets.py``:

    python3 scripts/rebuild-cursor-binaries.py
"""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import cairo
import gi

gi.require_version("Rsvg", "2.0")
from gi.repository import Rsvg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / "config/includes.chroot/usr/share/icons/catppuccin-mocha-dark-cursors"
CURSORS = THEME / "cursors"
SCALABLE = THEME / "cursors_scalable"
IMAGE_TYPE = 0xFFFD0002


def read_images(path: Path) -> list[tuple[int, int, int, int, int, int]]:
    data = path.read_bytes()
    magic, header, _version, ntoc = struct.unpack_from("<4sIII", data, 0)
    if magic != b"Xcur":
        raise ValueError(f"{path} is not an Xcursor file")
    images = []
    for index in range(ntoc):
        kind, _subtype, position = struct.unpack_from("<III", data, header + index * 12)
        if kind != IMAGE_TYPE:
            continue
        (_size, _kind, nominal, _version, width, height, xhot, yhot, delay) = (
            struct.unpack_from("<IIIIIIIII", data, position)
        )
        images.append((nominal, width, height, xhot, yhot, delay))
    return images


def render(svg: Path, width: int, height: int, output: Path) -> None:
    handle = Rsvg.Handle.new_from_file(str(svg))
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    viewport = Rsvg.Rectangle()
    viewport.x = 0
    viewport.y = 0
    viewport.width = width
    viewport.height = height
    handle.render_document(cairo.Context(surface), viewport)
    surface.write_to_png(str(output))


def rebuild(name: str, workdir: Path) -> None:
    target = CURSORS / name
    frames = json.loads((SCALABLE / name / "metadata.json").read_text(encoding="utf-8"))
    if not frames:
        return

    lines: list[str] = []
    for nominal, width, height, xhot, yhot, delay in read_images(target):
        for frame in frames:
            svg = SCALABLE / name / frame["filename"]
            png = workdir / f"{name}-{nominal}-{svg.stem}.png"
            render(svg, width, height, png)
            frame_delay = frame.get("delay", delay)
            lines.append(f"{nominal} {xhot} {yhot} {png.name} {frame_delay}")

    config = workdir / f"{name}.cfg"
    config.write_text("\n".join(lines) + "\n", encoding="utf-8")
    built = workdir / name
    subprocess.run(
        ["xcursorgen", str(config), str(built)],
        check=True,
        cwd=workdir,
    )
    shutil.copyfile(built, target)


def main() -> None:
    names = sorted(
        path.name
        for path in CURSORS.iterdir()
        if path.is_file() and not path.is_symlink()
    )
    missing = [name for name in names if not (SCALABLE / name / "metadata.json").is_file()]
    if missing:
        raise SystemExit("missing scalable source for: " + ", ".join(missing))
    with tempfile.TemporaryDirectory(prefix="foamy-cursors-") as tmp:
        workdir = Path(tmp)
        for name in names:
            rebuild(name, workdir)
            print(f"rebuilt {name}")
    print(f"rebuilt {len(names)} cursor binaries")


if __name__ == "__main__":
    main()
