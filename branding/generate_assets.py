#!/usr/bin/env python3
"""Generate FoamyOS branding assets with Pillow.

The ASCII wordmark in ``logo.txt`` (the same file fastfetch uses) drives the
login art, Plymouth and boot splash. The square application icon is rendered
from ``applogo.txt`` so the app-icon logo can be edited independently.

Wallpapers in ``wallpapers/`` are prepared and installed as selectable GNOME
backgrounds. The default desktop wallpaper is the dark ``Foam 03`` photo; the
GDM/login art is a tinted version with the wordmark.

Produces and installs:
  foamyos-login.jpg      - 3840x2160 GDM/login art (default wallpaper source)
  foamyos-logo.png       - 512x512 app icon / GDM logo / tour logo (applogo.txt)
  foamyos-wordmark.png   - wide transparent wordmark for Plymouth and boot
  foamyos-splash.png     - 640x480 ISOLINUX boot-menu background
  foam-01.jpg .. foam-NN.jpg - selectable desktop wallpapers
"""

from __future__ import annotations

import hashlib
import random
import shutil
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOGO_TXT = ROOT / "logo.txt"
APP_LOGO_TXT = ROOT / "applogo.txt"
INCLUDES = ROOT / "config/includes.chroot"
BINARY = ROOT / "config/includes.binary"
FONT_DIR = INCLUDES / "usr/share/fonts/truetype/foamyos-nerd"
FONT_REG = FONT_DIR / "JetBrainsMonoNerdFontMono-Regular.ttf"
FONT_BOLD = FONT_DIR / "JetBrainsMonoNerdFontMono-Bold.ttf"
WALLPAPER_DIR = INCLUDES / "usr/share/backgrounds/foamyos"
WALLPAPER_SOURCE = ROOT / "wallpapers"
BAR_PROPERTIES = INCLUDES / "usr/share/gnome-background-properties/foamyos.xml"
DEFAULT_WALLPAPER = "foam-03.jpg"

# FoamyOS dark palette: near-black surfaces, warm paper text and muted accents.
CRUST = "#070709"
MANTLE = "#0d0d10"
BASE = "#131316"
SURFACE0 = "#1d1d22"
SURFACE1 = "#2a2a31"
SURFACE2 = "#3a3a43"
OVERLAY0 = "#5f5f68"
OVERLAY1 = "#81818a"
SUBTEXT0 = "#b4aea3"
SUBTEXT1 = "#d2ccc0"
TEXT = "#ece6da"
ROSEWATER = "#e6d6c4"
PINK = "#c7a49a"
MAUVE = "#b29a86"
RED = "#b56b63"
MAROON = "#8d5f5a"
PEACH = "#c59a6b"
YELLOW = "#c9b47a"
GREEN = "#8d9d7a"
TEAL = "#7f9a90"
SKY = "#8fa39f"
SAPPHIRE = "#94a09d"
BLUE = "#a7b0ac"
LAVENDER = "#c9bfae"


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def rgba(color: str, alpha: int) -> tuple[int, int, int, int]:
    return (*hex_rgb(color), alpha)


def vertical_gradient(size: tuple[int, int], top: str, bottom: str) -> Image.Image:
    width, height = size
    start, end = hex_rgb(top), hex_rgb(bottom)
    strip = Image.new("RGB", (1, height))
    pixels = strip.load()
    for y in range(height):
        t = y / max(height - 1, 1)
        pixels[0, y] = tuple(round(start[i] + (end[i] - start[i]) * t) for i in range(3))
    return strip.resize(size).convert("RGBA")


def cover(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Scale and center-crop an image to exactly fill ``size``."""
    target_w, target_h = size
    scale = max(target_w / image.width, target_h / image.height)
    resized = image.resize(
        (max(1, round(image.width * scale)), max(1, round(image.height * scale))),
        Image.Resampling.LANCZOS,
    )
    left = (resized.width - target_w) // 2
    top = (resized.height - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def add_mottle(image: Image.Image, blocks: int = 24, strength: int = 8,
               seed: int = 11) -> Image.Image:
    """Apply a low-frequency tonal variation to break up flat areas."""
    image = image.convert("RGBA")
    width, height = image.size
    rows = max(2, round(blocks * height / width))
    rng = random.Random(seed)
    small = Image.new("L", (blocks, rows))
    small.putdata([
        rng.randint(128 - strength, 128 + strength)
        for _ in range(blocks * rows)
    ])
    texture = small.resize(image.size, Image.Resampling.BICUBIC)
    layer = Image.merge("RGBA", (texture, texture, texture,
                                 Image.new("L", image.size, 22)))
    return Image.alpha_composite(image, layer)


def add_grain(image: Image.Image, strength: int = 16, alpha: int = 18,
              seed: int = 7) -> Image.Image:
    """Add a fine monochrome grain layer."""
    image = image.convert("RGBA")
    random.seed(seed)
    noise = Image.effect_noise(image.size, strength).convert("L")
    layer = Image.merge("RGBA", (noise, noise, noise,
                                 Image.new("L", image.size, alpha)))
    return Image.alpha_composite(image, layer)


def add_vignette(image: Image.Image, strength: int = 120) -> Image.Image:
    """Darken the edges so the centre stays readable."""
    image = image.convert("RGBA")
    width, height = image.size
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((-width * 0.16, -height * 0.16,
                  width * 1.16, height * 1.16), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(min(width, height) * 0.16))
    edge = Image.eval(mask, lambda value: 255 - value)
    edge = edge.point(lambda value: value * strength // 255)
    dark = Image.new("RGBA", (width, height), (4, 4, 5, 255))
    dark.putalpha(edge)
    return Image.alpha_composite(image, dark)


def discover_wallpapers() -> list[Path]:
    """Return unique wallpaper files from the ``wallpapers/`` folder."""
    if not WALLPAPER_SOURCE.is_dir():
        return []
    found: list[Path] = []
    seen: set[str] = set()
    for path in sorted(WALLPAPER_SOURCE.iterdir()):
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        digest = hashlib.sha1(path.read_bytes()).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        found.append(path)
    return found


def prepare_wallpaper(source: Path, destination: Path) -> None:
    image = Image.open(source)
    image = ImageOps.exif_transpose(image).convert("RGB")
    if image.width > 3840:
        image = image.resize(
            (3840, round(image.height * 3840 / image.width)),
            Image.Resampling.LANCZOS,
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, "JPEG", quality=92, optimize=True, progressive=True)


def install_wallpapers() -> tuple[list[str], Path | None]:
    """Install wallpapers and the GNOME background catalogue."""
    sources = discover_wallpapers()
    WALLPAPER_DIR.mkdir(parents=True, exist_ok=True)
    names: list[str] = []
    default_source: Path | None = None
    for index, source in enumerate(sources, start=1):
        name = f"foam-{index:02d}.jpg"
        prepare_wallpaper(source, WALLPAPER_DIR / name)
        names.append(name)
        if default_source is None or "breno-machado" in source.name:
            default_source = source
        print(f"installed wallpaper {name} from {source.name}")

    BAR_PROPERTIES.parent.mkdir(parents=True, exist_ok=True)
    entries = []
    for index, name in enumerate(names, start=1):
        filename = f"/usr/share/backgrounds/foamyos/{name}"
        label = escape(f"Foam {index:02d}")
        entries.append(
            "  <wallpaper deleted=\"false\">\n"
            f"    <name>{label}</name>\n"
            f"    <filename>{filename}</filename>\n"
            f"    <filename-dark>{filename}</filename-dark>\n"
            "    <options>zoom</options>\n"
            "    <shade_type>solid</shade_type>\n"
            "    <pcolor>#0b0b0f</pcolor>\n"
            "    <scolor>#141417</scolor>\n"
            "  </wallpaper>"
        )
    BAR_PROPERTIES.write_text(
        '<?xml version="1.0"?>\n'
        '<!DOCTYPE wallpapers SYSTEM "gnome-wp-list.dtd">\n'
        "<wallpapers>\n" + "\n".join(entries) + "\n</wallpapers>\n",
        encoding="utf-8",
    )
    print(f"wrote {BAR_PROPERTIES}")
    return names, default_source


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_BOLD if bold else FONT_REG), size)


def read_logo(path: Path = LOGO_TXT) -> str:
    text = path.read_text(encoding="utf-8")
    lines = [line.rstrip() for line in text.splitlines()]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def ascii_logo(text: str, size: int, top: str = BLUE, bottom: str = MAUVE,
               spacing: float = 0.94) -> Image.Image:
    """Render the FIGlet wordmark as a tight RGBA image with a vertical gradient."""
    face = font(size, bold=True)
    lines = text.splitlines() or [text]
    line_h = max(1, int(size * spacing))
    char_w = max(1.0, face.getlength("M"))
    pad = size * 2
    width = int(max(len(line) for line in lines) * char_w) + pad * 2
    height = line_h * len(lines) + pad * 2
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    for index, line in enumerate(lines):
        draw.text((pad, pad + index * line_h), line, font=face, fill=255)
    bbox = mask.getbbox()
    if not bbox:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    mask = mask.crop(bbox)
    gradient = vertical_gradient(mask.size, top, bottom)
    out = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    out.paste(gradient, (0, 0), mask)
    return out


def fit(image: Image.Image, max_w: int, max_h: int) -> Image.Image:
    scale = min(max_w / image.width, max_h / image.height)
    return image.resize(
        (max(1, int(image.width * scale)), max(1, int(image.height * scale))),
        Image.Resampling.LANCZOS,
    )


def paste_glow(canvas: Image.Image, image: Image.Image, xy: tuple[int, int],
               color: str, blur: int, alpha: int = 110) -> None:
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    tint = Image.new("RGBA", image.size, rgba(color, alpha))
    glow.paste(tint, xy, image)
    glow = glow.filter(ImageFilter.GaussianBlur(blur))
    canvas.alpha_composite(glow)
    canvas.alpha_composite(image, xy)


def make_login_art(path: Path, source: Path | None = None) -> None:
    width, height = 3840, 2160
    if source and source.is_file():
        photo = ImageOps.exif_transpose(Image.open(source)).convert("RGB")
        art = cover(photo, (width, height))
        art = ImageEnhance.Color(art).enhance(0.58)
        art = ImageEnhance.Brightness(art).enhance(0.52)
        art = art.convert("RGBA")
        wash = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        wash_draw = ImageDraw.Draw(wash)
        for y in range(height):
            t = y / max(1, height - 1)
            wash_draw.line((0, y, width, y), fill=(4, 4, 5, int(64 + 158 * t)))
        art = Image.alpha_composite(art, wash)
    else:
        art = vertical_gradient((width, height), BASE, CRUST)

    art = add_mottle(art, blocks=26, strength=8, seed=5)
    art = add_grain(art, strength=16, alpha=18, seed=9)
    art = add_vignette(art, strength=110)

    logo = ascii_logo(read_logo(), 150, TEXT, PEACH)
    logo = fit(logo, int(width * 0.48), int(height * 0.15))
    logo_x = (width - logo.width) // 2
    logo_y = int(height * 0.58)
    shadow = Image.new("RGBA", art.size, (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", logo.size, (0, 0, 0, 120)),
                 (logo_x + 4, logo_y + 6), logo)
    art = Image.alpha_composite(art, shadow.filter(ImageFilter.GaussianBlur(6)))
    art.alpha_composite(logo, (logo_x, logo_y))

    draw = ImageDraw.Draw(art)
    draw.text((width // 2, logo_y + logo.height + 34), "FOAMYOS 26.3 "Owl"",
              font=font(40, True), fill=rgba(SUBTEXT0, 235), anchor="ma")
    draw.line((width // 2 - int(width * 0.08), logo_y + logo.height + 100,
               width // 2 + int(width * 0.08), logo_y + logo.height + 100),
              fill=rgba(PEACH, 160), width=2)
    art.convert("RGB").save(path, "JPEG", quality=90, optimize=True,
                            progressive=True)
    print(f"wrote {path} ({path.stat().st_size // 1024} KiB)")


def make_logo(path: Path) -> None:
    size = 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=96,
                           fill=rgba(CRUST, 255))
    draw.rounded_rectangle((14, 14, size - 15, size - 15), radius=84,
                           outline=rgba(PEACH, 76), width=2)
    draw.rounded_rectangle((30, 30, size - 31, size - 31), radius=70,
                           fill=rgba(MANTLE, 255),
                           outline=rgba(SURFACE1, 200), width=1)
    logo = ascii_logo(read_logo(APP_LOGO_TXT), 40, TEXT, PEACH)
    logo = fit(logo, size - 120, 190)
    img.alpha_composite(logo, ((size - logo.width) // 2,
                               (size - logo.height) // 2 - 10))
    draw = ImageDraw.Draw(img)
    draw.text((size // 2, size - 92), "FOAMYOS", font=font(18, True),
              fill=rgba(SUBTEXT0, 220), anchor="mm")
    draw.line((size // 2 - 34, size - 60, size // 2 + 34, size - 60),
              fill=rgba(PEACH, 120), width=1)
    img.save(path, "PNG", optimize=True)
    print(f"wrote {path} ({path.stat().st_size // 1024} KiB)")


def make_wordmark(path: Path) -> None:
    logo = ascii_logo(read_logo(), 72, BLUE, MAUVE)
    canvas = Image.new("RGBA", (logo.width + 120, logo.height + 90), (0, 0, 0, 0))
    paste_glow(canvas, logo, (60, 45), BLUE, 18, 80)
    d = ImageDraw.Draw(canvas)
    d.line((60, logo.height + 55, canvas.width - 60, logo.height + 55),
           fill=rgba(MAUVE, 150), width=2)
    canvas.save(path, "PNG", optimize=True)
    print(f"wrote {path} ({path.stat().st_size // 1024} KiB)")


def make_wordmark_svg(path: Path) -> None:
    """Write a scalable copy of the ASCII wordmark for desktop/boot tooling."""
    lines = read_logo().splitlines()
    font_size = 22
    line_h = font_size * 0.94
    char_w = font_size * 0.6
    pad = 24
    width = max(len(line) for line in lines) * char_w + pad * 2
    height = len(lines) * line_h + pad * 2
    spans = "".join(
        f'<tspan x="{pad}" y="{pad + (index + 1) * line_h:.1f}">{escape(line)}</tspan>'
        for index, line in enumerate(lines)
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" '
        f'height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}">\n'
        "  <defs>\n"
        '    <linearGradient id="foamy" x1="0" y1="0" x2="0" y2="1">\n'
        f'      <stop offset="0%" stop-color="{BLUE}"/>\n'
        f'      <stop offset="100%" stop-color="{MAUVE}"/>\n'
        "    </linearGradient>\n"
        "  </defs>\n"
        '  <text xml:space="preserve" '
        'font-family="\'JetBrainsMono Nerd Font Mono\', \'JetBrains Mono\', monospace" '
        f'font-size="{font_size}" fill="url(#foamy)">{spans}</text>\n'
        "</svg>\n"
    )
    path.write_text(svg, encoding="utf-8")
    print(f"wrote {path} ({path.stat().st_size // 1024} KiB)")


def make_splash(path: Path) -> None:
    width, height = 640, 480
    img = vertical_gradient((width, height), CRUST, BASE)
    img = add_mottle(img, blocks=12, strength=6, seed=3)
    img = add_grain(img, strength=14, alpha=18, seed=4)
    img = add_vignette(img, strength=96)

    logo = ascii_logo(read_logo(), 13, TEXT, PEACH)
    logo = fit(logo, 300, 54)
    img.alpha_composite(logo, (28, 24))

    draw = ImageDraw.Draw(img)
    draw.text((width - 28, 30), "26.3 "Owl"  /  LIVE", font=font(12, True),
              fill=rgba(SUBTEXT0, 235), anchor="ra")
    draw.text((width - 28, 50), "debian 13  ·  bios", font=font(10),
              fill=rgba(OVERLAY1, 220), anchor="ra")
    draw.line((28, 96, width - 28, 96), fill=rgba(PEACH, 110), width=1)
    draw.text((28, height - 42), "FOAMYOS", font=font(11, True),
              fill=rgba(PEACH, 200))
    draw.text((width - 28, height - 42), "press enter", font=font(10),
              fill=rgba(OVERLAY1, 200), anchor="ra")

    img.convert("RGB").save(path, "PNG", optimize=True)
    print(f"wrote {path} ({path.stat().st_size // 1024} KiB)")


def install(src: Path, destinations: list[Path]) -> None:
    for dest in destinations:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)


def main() -> None:
    HERE.mkdir(parents=True, exist_ok=True)

    login = HERE / "foamyos-login.jpg"
    logo = HERE / "foamyos-logo.png"
    wordmark = HERE / "foamyos-wordmark.png"
    wordmark_svg = HERE / "foamyos-wordmark.svg"
    splash = HERE / "foamyos-splash.png"

    names, default_source = install_wallpapers()
    make_login_art(login, default_source)
    make_logo(logo)
    make_wordmark(wordmark)
    make_wordmark_svg(wordmark_svg)
    make_splash(splash)

    branding = INCLUDES / "usr/share/foamyos/branding"
    plymouth = INCLUDES / "usr/share/plymouth/themes/foamyos"
    install(login, [
        branding / "foamyos-login.jpg",
        INCLUDES / "usr/share/backgrounds/foamyos/foamyos-login.jpg",
    ])
    for stale in (
        HERE / "foamyos-wallpaper.png",
        branding / "foamyos-wallpaper.png",
        INCLUDES / "usr/share/backgrounds/foamyos/foamyos-wallpaper.png",
    ):
        stale.unlink(missing_ok=True)
    if names:
        print(f"default wallpaper: {DEFAULT_WALLPAPER} "
              f"(source: {default_source.name if default_source else 'none'})")
    install(logo, [
        branding / "foamyos-logo.png",
        INCLUDES / "usr/share/icons/hicolor/512x512/apps/foamyos.png",
        # Fallback used by the os-release LOGO= lookup in Settings.
        INCLUDES / "usr/share/pixmaps/foamyos.png",
        plymouth / "foamyos-logo.png",
    ])
    install(wordmark, [
        branding / "foamyos-wordmark.png",
        plymouth / "foamyos-wordmark.png",
    ])
    install(wordmark_svg, [
        branding / "foamyos-wordmark.svg",
        plymouth / "foamyos-wordmark.svg",
        # Retire the old mascot SVG in the active theme.
        plymouth / "foamyos-logo.svg",
        ROOT / "plymouth/foamyos-logo.svg",
    ])
    install(splash, [BINARY / "isolinux/splash.png"])
    install(LOGO_TXT, [INCLUDES / "usr/share/foamyos/logo.txt"])
    install(APP_LOGO_TXT, [INCLUDES / "usr/share/foamyos/applogo.txt"])

    print("branding assets installed into includes.chroot and includes.binary")


if __name__ == "__main__":
    main()
