#!/usr/bin/env python3
"""Recolor the vendored GTK/SVG theme to the FoamyOS dark palette.

The theme in ``config/includes.chroot/usr/share/themes`` is based on a
Catppuccin Mocha build. This script rewrites its CSS, SVG and theme files so
the widgets, icons and titlebars use the same muted palette as the wallpapers,
shell theme and terminal.

Run from the repository root after updating the theme:

    python3 scripts/recolor-gtk-theme.py
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / (
    "config/includes.chroot/usr/share/themes/"
    "catppuccin-mocha-blue-standard+default"
)

# FoamyOS dark palette: near-black surfaces, warm paper text, muted accents.
TARGET = [
    "070709", "0d0d10", "131316", "1d1d22", "2a2a31", "3a3a43",
    "5f5f68", "81818a", "8f8f97", "b4aea3", "d2ccc0", "ece6da",
    "e6d6c4", "d8c6b2", "c7a49a", "b29a86", "b56b63", "8d5f5a",
    "c59a6b", "c9b47a", "8d9d7a", "7f9a90", "8fa39f", "94a09d",
    "a7b0ac", "c9bfae",
]

# Exact Catppuccin Mocha -> FoamyOS mappings. These also make the script
# idempotent and keep semantic colours (red, green, yellow) in the right family.
EXACT = {
    "11111b": "070709",
    "181825": "0d0d10",
    "1e1e2e": "131316",
    "313244": "1d1d22",
    "45475a": "2a2a31",
    "585b70": "3a3a43",
    "6c7086": "5f5f68",
    "7f849c": "81818a",
    "9399b2": "8f8f97",
    "a6adc8": "b4aea3",
    "bac2de": "d2ccc0",
    "cdd6f4": "ece6da",
    "f5e0dc": "e6d6c4",
    "f2cdcd": "d8c6b2",
    "f5c2e7": "c7a49a",
    "cba6f7": "b29a86",
    "f38ba8": "b56b63",
    "eba0ac": "8d5f5a",
    "fab387": "c59a6b",
    "f9e2af": "c9b47a",
    "a6e3a1": "8d9d7a",
    "94e2d5": "7f9a90",
    "89dceb": "8fa39f",
    "74c7ec": "94a09d",
    "89b4fa": "a7b0ac",
    "b4befe": "c9bfae",
    "eff1f5": "ece6da",
    "ffffff": "ece6da",
    "000000": "070709",
}

TARGET_RGB = [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in TARGET]


def nearest(rgb: tuple[int, int, int]) -> str:
    r, g, b = rgb
    rmean = (r + g) / 2.0
    best = "ece6da"
    best_d = 10 ** 18
    for pr, pg, pb in TARGET_RGB:
        dr, dg, db = r - pr, g - pg, b - pb
        distance = (
            (2 + rmean / 256.0) * dr * dr
            + 4 * dg * dg
            + (2 + (255 - rmean) / 256.0) * db * db
        )
        if distance < best_d:
            best_d = distance
            best = f"{pr:02x}{pg:02x}{pb:02x}"
    return best


HEX_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
RGB_RE = re.compile(r"(rgba?\()\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})")


def map_hex(match: re.Match[str]) -> str:
    value = match.group(1).lower()
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    if value in EXACT:
        return "#" + EXACT[value]
    return "#" + nearest(tuple(int(value[i:i + 2], 16) for i in (0, 2, 4)))


def recolor(text: str) -> str:
    # First convert rgba() triples through the same nearest-colour mapping,
    # then rewrite hexadecimal colours.
    def rgb_repl(match: re.Match[str]) -> str:
        prefix, red, green, blue = match.groups()
        new = nearest((int(red), int(green), int(blue)))
        r, g, b = (int(new[i:i + 2], 16) for i in (0, 2, 4))
        return "%s%d, %d, %d" % (prefix, r, g, b)

    text = RGB_RE.sub(rgb_repl, text)
    return HEX_RE.sub(map_hex, text)


def main() -> None:
    if not THEME.is_dir():
        raise SystemExit(f"theme directory not found: {THEME}")
    changed = 0
    for path in sorted(THEME.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in {".css", ".svg", ".theme", ".xml", ".themerc"}:
            continue
        original = path.read_text(encoding="utf-8", errors="replace")
        updated = recolor(original)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            changed += 1
    print(f"recolored {changed} theme files in {THEME}")


if __name__ == "__main__":
    main()
