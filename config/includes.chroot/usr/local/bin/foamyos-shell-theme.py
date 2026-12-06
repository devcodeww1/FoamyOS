#!/usr/bin/env python3
"""Recolor a GNOME Shell theme gresource to the FoamyOS dark palette.

Works with the stock Debian shell gresource as well as the vendored Ubuntu
Yaru one. GNOME Shell loads the shell stylesheet from the theme gresource, so
editing a loose gnome-shell.css is not enough: the CSS must be extracted from
the gresource, recolored and the gresource recompiled.

Usage:
    scripts/make-shell-theme.py SRC.gresource OUTDIR

OUTDIR receives gnome-shell-theme.gresource plus the recolored loose
gnome-shell.css / gnome-shell-dark.css fallbacks.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile

# FoamyOS dark palette: near-black surfaces, warm paper text and muted accents.
PALETTE = {
    "crust": "070709",
    "mantle": "0d0d10",
    "base": "131316",
    "surface0": "1d1d22",
    "surface1": "2a2a31",
    "surface2": "3a3a43",
    "overlay0": "5f5f68",
    "overlay1": "81818a",
    "overlay2": "8f8f97",
    "subtext0": "b4aea3",
    "subtext1": "d2ccc0",
    "text": "ece6da",
    "rosewater": "e6d6c4",
    "flamingo": "d8c6b2",
    "pink": "c7a49a",
    "mauve": "b29a86",
    "red": "b56b63",
    "maroon": "8d5f5a",
    "peach": "c59a6b",
    "yellow": "c9b47a",
    "green": "8d9d7a",
    "teal": "7f9a90",
    "sky": "8fa39f",
    "sapphire": "94a09d",
    "blue": "a7b0ac",
    "lavender": "c9bfae",
}

# Ubuntu/Yaru accent shades -> FoamyOS brass/sage family.
ACCENT = {
    "e95420": "c59a6b",  # Yaru accent orange
    "ef8661": "b29a86",
    "d34615": "a7b0ac",
    "f1916f": "c7a49a",
    "f99b11": "c9b47a",
    "e5a50a": "c9b47a",
}
ACCENT_RGB = {
    (233, 84, 32): (197, 154, 107),
    (233, 163, 138): (197, 154, 107),
    (239, 134, 97): (178, 154, 134),
    (211, 70, 21): (167, 176, 172),
    (249, 155, 17): (201, 180, 122),
    (229, 165, 10): (201, 180, 122),
}

PALETTE_RGB = [
    (tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)), h)
    for h in PALETTE.values()
]

# Geometry and elevation polish appended after recolouring. Kept colour-neutral
# on purpose: the shell keeps using its own accent and light/dark palette, so
# this stays correct for every variant. High-contrast is left untouched.
SHELL_POLISH = """
/* =========================================================================
 * FoamyOS shell polish
 * Calmer corner radii, softer depth and a little more breathing room.
 * St's shadow parser accepts one shadow per rule, so every rule uses one.
 * ========================================================================= */

#panel {
  box-shadow: 0 1px 6px rgba(0, 0, 0, 0.35);
}

.popup-menu-content,
.candidate-popup-content {
  border-radius: 14px;
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.42);
}

.popup-menu-item {
  border-radius: 8px;
}

.popup-sub-menu {
  border-radius: 0 0 8px 8px;
}

/* The quick-settings panel is large; give it a slightly wider radius than a
 * plain menu so it still reads as a distinct surface, without the stock 36px. */
.quick-settings {
  border-radius: 18px;
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.42);
}

.notification-banner {
  border-radius: 14px;
  box-shadow: 0 12px 30px rgba(0, 0, 0, 0.38);
}

.message {
  border-radius: 14px;
}

.modal-dialog {
  border-radius: 16px;
  box-shadow: 0 18px 44px rgba(0, 0, 0, 0.46);
}

.osd-window {
  border-radius: 16px;
  box-shadow: 0 10px 26px rgba(0, 0, 0, 0.38);
}

#dash .dash-background {
  border-radius: 20px;
}

.dash-label,
.window-caption,
.screenshot-ui-tooltip {
  border-radius: 10px;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.34);
}

.overview-tile,
.grid-search-result {
  border-radius: 18px;
}
"""


def nearest(rgb):
    r, g, b = rgb
    rmean = (r + g) / 2.0
    best = None
    best_d = 1e18
    for (pr, pg, pb), h in PALETTE_RGB:
        dr, dg, db = r - pr, g - pg, b - pb
        d = (2 + rmean / 256.0) * dr * dr + 4 * dg * dg + \
            (2 + (255 - rmean) / 256.0) * db * db
        if d < best_d:
            best_d, best = d, h
    return best


HEX_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
RGB_RE = re.compile(r"(rgba?\()\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})")


def map_hex(match):
    h = match.group(1).lower()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if h in ACCENT:
        return "#" + ACCENT[h]
    if h in PALETTE.values():
        return "#" + h
    return "#" + nearest(tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)))


def map_rgb(match):
    prefix, rs, gs, bs = match.groups()
    rgb = (int(rs), int(gs), int(bs))
    if rgb in ACCENT_RGB:
        rgb = ACCENT_RGB[rgb]
    else:
        h = nearest(rgb)
        rgb = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "%s%d, %d, %d" % (prefix, rgb[0], rgb[1], rgb[2])


def recolor(text):
    text = HEX_RE.sub(map_hex, text)
    return RGB_RE.sub(map_rgb, text)


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: make-shell-theme.py SRC.gresource OUTDIR")

    src, outdir = sys.argv[1], sys.argv[2]
    tmp = tempfile.mkdtemp(prefix="foamy-shell-")
    tree = os.path.join(tmp, "tree")
    os.makedirs(tree)

    prefix = "/org/gnome/shell/theme/"
    resources = subprocess.check_output(
        ["gresource", "list", src], text=True).splitlines()
    if not all(r.startswith(prefix) for r in resources):
        sys.exit("unexpected gresource layout")
    rels = [r[len(prefix):] for r in resources]
    for res, rel in zip(resources, rels):
        dest = os.path.join(tree, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        data = subprocess.check_output(["gresource", "extract", src, res])
        if res.endswith((".css", ".svg")):
            text = recolor(data.decode("utf-8", "replace"))
            if res.endswith(".css") and "high-contrast" not in res:
                text = text.rstrip() + "\n\n" + SHELL_POLISH
            data = text.encode("utf-8")
        with open(dest, "wb") as fh:
            fh.write(data)

    xml = os.path.join(tmp, "resources.xml")
    with open(xml, "w", encoding="utf-8") as fh:
        fh.write('<gresources><gresource prefix="/org/gnome/shell/theme">\n')
        for rel in rels:
            fh.write("  <file>%s</file>\n" % rel)
        fh.write("</gresource></gresources>\n")

    os.makedirs(outdir, exist_ok=True)
    target = os.path.join(outdir, "gnome-shell-theme.gresource")
    subprocess.check_call([
        "glib-compile-resources", "--sourcedir=" + tree,
        "--target=" + target, xml,
    ])

    for name in ("gnome-shell.css", "gnome-shell-dark.css"):
        loose = os.path.join(tree, "Yaru", name)
        if os.path.exists(loose):
            shutil.copy2(loose, os.path.join(outdir, name))

    shutil.rmtree(tmp)
    print("wrote", target, os.path.getsize(target), "bytes")


if __name__ == "__main__":
    main()
