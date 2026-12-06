#!/usr/bin/env python3
"""Generate Plymouth assets for the FoamyOS boot theme."""
import math, os, shutil
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.abspath(__file__))
# But we run from /tmp, so use absolute project path
ROOT = "/home/micro-mic/Desktop/projects/[it_is_here]/code editor/foamyos"
THEME = os.path.join(ROOT, "config/includes.chroot/usr/share/plymouth/themes/foamyos")
BRANDING = os.path.join(ROOT, "config/includes.chroot/usr/share/foamyos/branding")
SOURCE = os.path.join(ROOT, "plymouth")

CRUST = (17, 17, 27)       # #11111b
BASE = (30, 30, 46)        # #1e1e2e
SURFACE0 = (49, 50, 68)
SURFACE1 = (69, 71, 90)
BLUE = (137, 180, 250)
LAVENDER = (180, 190, 254)
MAUVE = (203, 166, 247)

def make_glow(size=512):
    img = Image.new("RGBA", (size, size), (0,0,0,0))
    draw = ImageDraw.Draw(img)
    c = size/2
    for r in range(int(size*0.48), 0, -2):
        t = r / (size*0.48)
        # blue-ish glow fading to transparent
        a = int(110 * (1-t) ** 2)
        col = (BLUE[0], BLUE[1], BLUE[2], a)
        draw.ellipse([c-r, c-r, c+r, c+r], fill=col)
    img = img.filter(ImageFilter.GaussianBlur(size*0.06))
    return img

def make_progress_bg(w=600, h=10):
    img = Image.new("RGBA", (w, h), (0,0,0,0))
    d = ImageDraw.Draw(img)
    r = h//2
    d.rounded_rectangle([0,0,w-1,h-1], radius=r, fill=SURFACE0 + (220,))
    return img

def make_progress_fill(w=600, h=10):
    img = Image.new("RGBA", (w, h), (0,0,0,0))
    d = ImageDraw.Draw(img)
    r = h//2
    # gradient-ish by drawing vertical strips
    for x in range(w):
        t = x / max(1, w-1)
        # blue -> mauve -> lavender gradient
        if t < 0.5:
            tt = t/0.5
            col = tuple(int(BLUE[i] + (MAUVE[i]-BLUE[i])*tt) for i in range(3))
        else:
            tt = (t-0.5)/0.5
            col = tuple(int(MAUVE[i] + (LAVENDER[i]-MAUVE[i])*tt) for i in range(3))
        d.line([(x,0),(x,h-1)], fill=col+(255,))
    # round corners via mask
    mask = Image.new("L", (w,h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0,0,w-1,h-1], radius=r, fill=255)
    img.putalpha(mask)
    return img

def make_spinner_frames(size=128, frames=12):
    out = []
    for frame in range(frames):
        ss = 4
        canvas = size*ss
        img = Image.new("RGBA", (canvas, canvas), (0,0,0,0))
        d = ImageDraw.Draw(img)
        center = canvas/2
        ring = canvas*0.34
        dot = canvas*0.055
        for i in range(frames):
            angle = (i / frames) * math.tau - math.pi/2
            x = center + math.cos(angle)*ring
            y = center + math.sin(angle)*ring
            trail = (frame - i) % frames
            alpha = int(255 * ((1 - trail/frames) ** 1.6))
            if alpha < 8: continue
            # color shifts slightly around ring (blue -> mauve)
            tt = i / frames
            col = tuple(int(BLUE[j] + (MAUVE[j]-BLUE[j])*tt) for j in range(3))
            d.ellipse([x-dot,y-dot,x+dot,y+dot], fill=col+(alpha,))
        out.append(img.resize((size,size), Image.LANCZOS))
    return out

def make_bubble(size=64):
    img = Image.new("RGBA", (size,size), (0,0,0,0))
    d = ImageDraw.Draw(img)
    m = 4
    d.ellipse([m,m,size-m-1,size-m-1], outline=BLUE+(120,), width=2)
    # highlight
    d.ellipse([size*0.25, size*0.22, size*0.42, size*0.38], fill=LAVENDER+(90,))
    img = img.filter(ImageFilter.GaussianBlur(0.5))
    return img

def make_background(w=1920, h=1080):
    # subtle vertical gradient dark base
    img = Image.new("RGBA", (w,h), CRUST+(255,))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1,h-1)
        col = tuple(int(CRUST[i] + (BASE[i]-CRUST[i])*(1-abs(t-0.4)*1.2)) for i in range(3))
        d.line([(0,y),(w,y)], fill=col+(255,))
    # soft central glow
    glow = Image.new("RGBA", (w,h), (0,0,0,0))
    gd = ImageDraw.Draw(glow)
    cx, cy = w*0.5, h*0.42
    rx, ry = w*0.28, h*0.28
    for i in range(120,0,-2):
        t = i/120
        a = int(35 * (1-t)**2)
        gd.ellipse([cx-rx*t, cy-ry*t, cx+rx*t, cy+ry*t], fill=BLUE+(a,))
    glow = glow.filter(ImageFilter.GaussianBlur(60))
    img = Image.alpha_composite(img, glow)
    # faint vignette
    vig = Image.new("RGBA",(w,h),(0,0,0,0))
    vd = ImageDraw.Draw(vig)
    for i in range(100):
        t = i/100
        a = int(90 * (t**2))
        inset = int(-w*0.1 + (w*0.6)*t)
        vd.rounded_rectangle([inset, inset, w-inset, h-inset], radius=200, outline=(0,0,0,a), width=20)
    vig = vig.filter(ImageFilter.GaussianBlur(40))
    img = Image.alpha_composite(img, vig)
    return img

def save(img, name):
    for d in (THEME, BRANDING, SOURCE):
        os.makedirs(d, exist_ok=True)
        img.save(os.path.join(d, name))
    print('  wrote', name)

def main():
    os.makedirs(THEME, exist_ok=True)
    os.makedirs(BRANDING, exist_ok=True)
    os.makedirs(SOURCE, exist_ok=True)
    save(make_glow(512), 'glow.png')
    save(make_progress_bg(600,10), 'progress-bg.png')
    save(make_progress_fill(600,10), 'progress-fill.png')
    save(make_bubble(64), 'bubble.png')
    frames = make_spinner_frames(128, 12)
    for i, fr in enumerate(frames):
        save(fr, f'spinner-{i}.png')
    # background (also used as wallpaper fallback? no, keep separate)
    bg = make_background(1920,1080)
    save(bg, 'background.png')
    print('done')

if __name__ == '__main__':
    main()
