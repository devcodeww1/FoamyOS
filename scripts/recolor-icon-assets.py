#!/usr/bin/env python3
"""Recolor the vendored cursors and icon theme to the FoamyOS dark palette.

Only exact Catppuccin Mocha hex values are rewritten. Brand colours, pure
white highlights and pure black outlines are left untouched, so application
icons keep their identity while the theme surfaces and accent colours match
the wallpapers, shell theme and GTK theme.

Run from the repository root after updating the vendored icons:

    python3 scripts/recolor-icon-assets.py
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = [
    ROOT / "config/includes.chroot/usr/share/icons/catppuccin-mocha-dark-cursors",
    ROOT / "config/includes.chroot/usr/share/icons/Catppuccin-SE",
]

# Exact Catppuccin Mocha -> FoamyOS mappings. Deliberately excludes #ffffff
# and #000000 so neutral icon artwork is not tinted.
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
}

HEX_RE = re.compile(r"#([0-9a-fA-F]{6})\b")


def replace(match: re.Match[str]) -> str:
    value = match.group(1).lower()
    new = EXACT.get(value)
    return "#" + new if new else match.group(0)


def main() -> None:
    total = 0
    for asset in ASSETS:
        if not asset.is_dir():
            raise SystemExit(f"asset directory not found: {asset}")
        changed = 0
        for path in sorted(asset.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in {".svg", ".css", ".theme", ".xml"}:
                continue
            original = path.read_text(encoding="utf-8", errors="replace")
            updated = HEX_RE.sub(replace, original)
            if updated != original:
                path.write_text(updated, encoding="utf-8")
                changed += 1
        total += changed
        print(f"recolored {changed} files in {asset}")
    print(f"recolored {total} files total")


if __name__ == "__main__":
    main()
