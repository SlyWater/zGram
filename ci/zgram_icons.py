#!/usr/bin/env python3
"""Draw the zGram icon family (AyuZ*) and store them in Swiftgram/AyuBranding/icons.json.

Sources are 1024x1024 JPEG images without alpha, as ci/ayugram_branding.py expects (each
under 1 MB). Needs Pillow and numpy (development machine only, not the iOS build):

    python3 ci/zgram_icons.py [--preview DIR]
"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SIZE = 1024
SS = 2
W = SIZE * SS

def col(hexstr):
    hexstr = hexstr.lstrip('#')
    return np.array([int(hexstr[i:i+2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0

def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
ux = xx / (W - 1)
uy = yy / (W - 1)

def blur(a, r):
    # a float array HxW (0..1)
    im = Image.fromarray(np.clip(a * 255.0, 0, 255).astype(np.uint8), 'L')
    im = im.filter(ImageFilter.GaussianBlur(r))
    return np.asarray(im, dtype=np.float32) / 255.0

def blur_rgb(a, r):
    im = Image.fromarray(np.clip(a * 255.0, 0, 255).astype(np.uint8), 'RGB')
    im = im.filter(ImageFilter.GaussianBlur(r))
    return np.asarray(im, dtype=np.float32) / 255.0

def z_mask(bbox=(0.27, 0.30, 0.73, 0.70), thick=0.115, round_r=0.014):
    L, T, R, B = bbox
    t = thick
    im = Image.new('L', (W, W), 0)
    d = ImageDraw.Draw(im)
    def px(p):
        return (p[0] * (W - 1), p[1] * (W - 1))
    # top & bottom bars as rounded rects
    for y0, y1 in ((T, T + t), (B - t, B)):
        d.rounded_rectangle([px((L, y0)), px((R, y1))], radius=t * 0.28 * W, fill=255)
    # diagonal band
    A = np.array([R - t * 0.55, T + t * 0.5])
    Bp = np.array([L + t * 0.55, B - t * 0.5])
    dvec = Bp - A
    dvec = dvec / np.linalg.norm(dvec)
    n = np.array([-dvec[1], dvec[0]])
    half = t * 0.5 * 1.14
    quad = [A + n * half, Bp + n * half, Bp - n * half, A - n * half]
    d.polygon([px(q) for q in quad], fill=255)
    m = np.asarray(im, dtype=np.float32) / 255.0
    # round corners smoothly
    r = round_r * W
    g = blur(m, r)
    m = smoothstep(g, 0.36, 0.64)
    return m

def outline(m, width_frac=0.012):
    inner = blur(m, width_frac * W * 0.9)
    inner = smoothstep(inner, 0.55, 0.85)
    return np.clip(m - inner, 0, 1)

def lin_grad(stops, angle=90.0):
    a = np.deg2rad(angle)
    dx, dy = np.cos(a), np.sin(a)
    proj = ux * dx + uy * dy
    proj = (proj - proj.min()) / (proj.max() - proj.min() + 1e-6)
    out = np.zeros((W, W, 3), dtype=np.float32)
    pos = [s[0] for s in stops]
    cols = np.array([col(s[1]) for s in stops])
    for c in range(3):
        out[..., c] = np.interp(proj, pos, cols[:, c])
    return out

def radial(cx, cy, radius, inner, outer, power=1.0):
    r = np.sqrt((ux - cx) ** 2 + (uy - cy) ** 2) / radius
    f = np.clip(r, 0, 1) ** power
    f = f[..., None]
    return col(inner) * (1 - f) + col(outer) * f

def screen(a, b):
    return 1 - (1 - a) * (1 - b)

def over(bg, color, alpha):
    a = alpha[..., None] if alpha.ndim == 2 else alpha
    return bg * (1 - a) + color * a

def finish(rgb):
    im = Image.fromarray(np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8), 'RGB')
    return im.resize((SIZE, SIZE), Image.LANCZOS)

def starfield(n, seed, size_range=(1.0, 2.6), bright=(0.4, 1.0)):
    rng = np.random.default_rng(seed)
    im = Image.new('F', (W, W), 0.0)
    d = ImageDraw.Draw(im)
    for _ in range(n):
        x = rng.uniform(0, W); y = rng.uniform(0, W)
        r = rng.uniform(*size_range) * SS * 0.6
        v = rng.uniform(*bright)
        d.ellipse([x - r, y - r, x + r, y + r], fill=v)
    a = np.asarray(im, dtype=np.float32)
    return a

def vignette(rgb, strength=0.35, radius=0.85):
    r = np.sqrt((ux - 0.5) ** 2 + (uy - 0.5) ** 2) / radius
    v = 1.0 - np.clip(r, 0, 1) ** 2 * strength
    return rgb * v[..., None]

def blob(img, cx, cy, radius, color, strength=1.0, power=1.6):
    r = np.sqrt((ux - cx) ** 2 + (uy - cy) ** 2) / radius
    w = (np.clip(1 - r, 0, 1) ** power) * strength
    c = col(color) if isinstance(color, str) else color
    return img * (1 - w[..., None]) + c * w[..., None]

def grid_dots(spacing, radius, strength=1.0):
    # dots on a square grid in unit space
    g = 1.0 / spacing
    fx = (ux * g) % 1.0 - 0.5
    fy = (uy * g) % 1.0 - 0.5
    d = np.sqrt(fx ** 2 + fy ** 2) * spacing
    a = smoothstep(radius, radius * 0.6, d) * strength
    return a

def shadow(mask, dx, dy, r):
    shifted = np.roll(np.roll(mask, int(dy * W), axis=0), int(dx * W), axis=1)
    return blur(shifted, r)

def style_midnight():
    m = z_mask()
    bg = lin_grad([(0, '#251b48'), (0.55, '#120e26'), (1, '#07060f')], 90)
    bg = blob(bg, 0.5, 0.36, 0.62, '#3a2a6e', 0.55)
    # rays
    ang = np.arctan2(uy - 0.5, ux - 0.5)
    rays = (np.sin(ang * 14.0) * 0.5 + 0.5) ** 2
    rad = np.sqrt((ux - 0.5) ** 2 + (uy - 0.5) ** 2)
    bg = bg * (1 + (rays * np.clip(rad * 1.4, 0, 1) * 0.10)[..., None])
    sh = shadow(m, 0.0, 0.02, 0.045 * W)
    bg = bg * (1 - sh[..., None] * 0.55)
    glow = blur(m, 0.10 * W)
    bg = screen(bg, col('#7c5cff') * (glow[..., None] * 0.28))
    zf = lin_grad([(0, '#ffffff'), (0.45, '#efe6ff'), (1, '#c2adf6')], 80)
    # subtle left-top sheen inside the mark
    sheen = smoothstep(ux + uy, 0.55, 1.25)[..., None] * 0.16
    zf = np.clip(zf + sheen, 0, 1)
    out = over(bg, zf, m)
    return vignette(out, 0.35)

def style_neon():
    m = z_mask()
    bg = radial(0.5, 0.5, 0.85, '#140b2b', '#030208')
    # faint grid
    gl = ((np.abs(((ux * 12) % 1.0) - 0.5) > 0.49) | (np.abs(((uy * 12) % 1.0) - 0.5) > 0.49)).astype(np.float32)
    bg = over(bg, col('#6a4dff') * np.ones_like(bg), gl * 0.07)
    bg = screen(bg, col('#7a2cff') * (blur(m, 0.13 * W)[..., None] * 0.55))
    bg = screen(bg, col('#19d8ff') * (blur(m, 0.045 * W)[..., None] * 0.70))
    bg = screen(bg, col('#ffffff') * (blur(m, 0.012 * W)[..., None] * 0.45))
    zf = lin_grad([(0, '#c8fbff'), (0.3, '#45d6ff'), (0.62, '#7f6bff'), (1, '#ff73e6')], 35)
    zf = np.clip(zf + (blur(m, 0.02 * W) * 0.25)[..., None], 0, 1)
    out = over(bg, zf, m)
    edge = outline(m, 0.006)
    out = screen(out, col('#ffffff') * (edge[..., None] * 0.55))
    return vignette(out, 0.25)

def style_paper():
    m = z_mask()
    bg = lin_grad([(0, '#f7f4ee'), (1, '#e9e4d8')], 90)
    dots = grid_dots(0.125, 0.0075)
    bg = over(bg, col('#b8b1a1') * np.ones_like(bg), dots * 0.45)
    # violet accent dot
    dotm = smoothstep(np.sqrt((ux - 0.795) ** 2 + (uy - 0.755) ** 2), 0.041, 0.037)
    shd = shadow(dotm, 0.0, 0.012, 0.02 * W)
    bg = bg * (1 - shd[..., None] * 0.28)
    sh = shadow(m, 0.0, 0.018, 0.035 * W)
    bg = bg * (1 - sh[..., None] * 0.30)
    zf = lin_grad([(0, '#2a2a33'), (0.5, '#17171d'), (1, '#0b0b0f')], 90)
    out = over(bg, zf, m)
    dfill = lin_grad([(0, '#b9a4ff'), (1, '#6b46f5')], 70)
    out = over(out, dfill, dotm)
    return vignette(out, 0.10)

def style_terminal():
    m = z_mask()
    bg = radial(0.5, 0.5, 0.9, '#0a2a17', '#030d07')
    # scanlines
    scan = (np.sin(yy * np.pi / (4.0 * SS)) * 0.5 + 0.5)
    bg = bg * (1 - scan[..., None] * 0.16)
    bg = screen(bg, col('#16ff74') * (blur(m, 0.11 * W)[..., None] * 0.42))
    bg = screen(bg, col('#7bffb3') * (blur(m, 0.03 * W)[..., None] * 0.55))
    zf = lin_grad([(0, '#d6ffe6'), (0.35, '#45ff96'), (1, '#07a34e')], 90)
    zf = zf * (1 - scan[..., None] * 0.14)
    out = over(bg, zf, m)
    edge = outline(m, 0.006)
    out = screen(out, col('#d9ffe9') * (edge[..., None] * 0.35))
    # cursor block
    cur = ((ux > 0.41) & (ux < 0.59) & (uy > 0.775) & (uy < 0.805)).astype(np.float32)
    out = over(out, col('#39ff8c') * np.ones_like(out), cur * 0.85)
    out = screen(out, col('#39ff8c') * (blur(cur, 0.012 * W)[..., None] * 0.6))
    return vignette(out, 0.3)

def style_gold():
    m = z_mask()
    bg = radial(0.5, 0.34, 0.85, '#2b2113', '#060504')
    bg = screen(bg, col('#c8963c') * (blur(m, 0.12 * W)[..., None] * 0.22))
    sh = shadow(m, 0.0, 0.02, 0.04 * W)
    bg = bg * (1 - sh[..., None] * 0.6)
    zf = lin_grad([(0, '#fff6cf'), (0.22, '#f0d078'), (0.42, '#a8721f'), (0.55, '#ffe9a6'), (0.72, '#d19c3c'), (1, '#7c4e12')], 62)
    # diagonal specular band
    band = smoothstep((ux + uy), 0.78, 0.86) * smoothstep(-(ux + uy), -1.18, -1.10)
    zf = np.clip(zf + band[..., None] * 0.20, 0, 1)
    out = over(bg, zf, m)
    edge = outline(m, 0.005)
    out = screen(out, col('#fff3c9') * (edge[..., None] * 0.30))
    return vignette(out, 0.35)

def style_glass():
    m = z_mask()
    bg = lin_grad([(0, '#5b7bff'), (0.5, '#a66bff'), (1, '#ff7fbf')], 55)
    bg = blob(bg, 0.22, 0.18, 0.62, '#57d8ff', 0.75)
    bg = blob(bg, 0.82, 0.24, 0.55, '#ff9c6e', 0.45)
    bg = blob(bg, 0.55, 0.92, 0.7, '#6e3cff', 0.5)
    sh = shadow(m, 0.0, 0.025, 0.045 * W)
    bg = bg * (1 - sh[..., None] * 0.35)
    glow = blur(m, 0.07 * W)
    bg = screen(bg, col('#ffffff') * (glow[..., None] * 0.20))
    # frosted body: translucent white with vertical sheen
    body = lin_grad([(0, '#ffffff'), (0.5, '#f1f2ff'), (1, '#dfe6ff')], 90)
    alpha = m * 0.42
    out = over(bg, body, alpha)
    # inner top sheen
    top = smoothstep(uy, 0.28, 0.62) * m
    out = over(out, col('#ffffff') * np.ones_like(out), top * 0.22)
    edge = outline(m, 0.011)
    out = over(out, col('#ffffff') * np.ones_like(out), edge * 0.90)
    # bottom-right rim tint
    tint = outline(m, 0.016) * smoothstep(ux + uy, 1.0, 1.4)
    out = over(out, col('#bfc8ff') * np.ones_like(out), tint * 0.35)
    return vignette(out, 0.12)

def style_pixel():
    m = z_mask()
    bg = lin_grad([(0, '#1c0f3d'), (1, '#0d0722')], 90)
    n = 16
    cell = 1.0 / n
    gx = np.floor(ux * n)
    gy = np.floor(uy * n)
    # checker cells
    chk = ((gx + gy) % 2 == 0).astype(np.float32)
    bg = over(bg, col('#5a3bd6') * np.ones_like(bg), chk * 0.09)
    # cell grid lines
    line = ((np.abs(((ux * n) % 1.0) - 0.5) > 0.47) | (np.abs(((uy * n) % 1.0) - 0.5) > 0.47)).astype(np.float32)
    bg = over(bg, col('#8f6cff') * np.ones_like(bg), line * 0.10)
    pattern = [
        "##########",
        "##########",
        "......###.",
        ".....###..",
        "....###...",
        "...###....",
        "..###.....",
        ".###......",
        "##########",
        "##########",
    ]
    ox, oy = 3, 3
    pix = np.zeros((W, W), dtype=np.float32)
    for r, row in enumerate(pattern):
        for c, ch in enumerate(row):
            if ch == '#':
                x0, x1 = (ox + c) * cell, (ox + c + 1) * cell
                y0, y1 = (oy + r) * cell, (oy + r + 1) * cell
                pix[(((ux >= x0) & (ux < x1)) & ((uy >= y0) & (uy < y1)))] = 1.0
    # 3d block shadow: shifted 1 cell right/down
    threed = np.roll(np.roll(pix, int(cell * W), axis=0), int(cell * W), axis=1)
    bg = over(bg, col('#35206e') * np.ones_like(bg), threed * 0.9)
    bg = screen(bg, col('#9a6cff') * (blur(pix, 0.06 * W)[..., None] * 0.35))
    zf = lin_grad([(0, '#ffffff'), (0.4, '#eadfff'), (1, '#b592ff')], 85)
    out = over(bg, zf, pix)
    hl = pix * (1 - np.roll(np.roll(pix, 2, axis=0), 2, axis=1))
    out = over(out, col('#ffffff') * np.ones_like(out), hl * 0.35)
    return vignette(out, 0.25)

def style_ember():
    m = z_mask()
    bg = radial(0.5, 0.64, 0.95, '#3d1407', '#0b0403')
    bg = blob(bg, 0.5, 0.25, 0.6, '#2a0c06', 0.5)
    stars = starfield(90, 7, size_range=(0.8, 2.4), bright=(0.2, 0.9))
    stars = blur(stars, 1.2 * SS)
    bg = screen(bg, col('#ff7a1a') * (stars[..., None] * 0.8 * (1 - np.clip(m * 1.2, 0, 1))[..., None]))
    bg = screen(bg, col('#ff5b00') * (blur(m, 0.12 * W)[..., None] * 0.50))
    bg = screen(bg, col('#ffb347') * (blur(m, 0.035 * W)[..., None] * 0.55))
    sh = shadow(m, 0.0, 0.02, 0.04 * W)
    bg = bg * (1 - sh[..., None] * 0.45)
    zf = lin_grad([(0, '#ffe9a6'), (0.3, '#ffab3d'), (0.68, '#ff5a14'), (1, '#b4150a')], 92)
    out = over(bg, zf, m)
    edge = outline(m, 0.005)
    out = screen(out, col('#ffe4a8') * (edge[..., None] * 0.35))
    return vignette(out, 0.32)

def style_ghost():
    m = z_mask()
    bg = lin_grad([(0, '#1a1836'), (0.55, '#0f0d22'), (1, '#060510')], 90)
    bg = blob(bg, 0.3, 0.25, 0.6, '#3a2f7a', 0.45)
    bg = blob(bg, 0.78, 0.75, 0.55, '#2a1b55', 0.45)
    stars = starfield(150, 21, size_range=(0.7, 2.2), bright=(0.25, 1.0))
    stars = blur(stars, 0.9 * SS)
    bg = screen(bg, col('#dcd4ff') * (stars[..., None] * 0.85))
    bg = screen(bg, col('#7d5cff') * (blur(m, 0.14 * W)[..., None] * 0.50))
    bg = screen(bg, col('#b9a4ff') * (blur(m, 0.04 * W)[..., None] * 0.35))
    fill = lin_grad([(0, '#ffffff'), (0.5, '#ddd2ff'), (1, '#8f78f0')], 85)
    out = over(bg, fill, m * 0.24)
    edge = outline(m, 0.010)
    edge = blur(edge, 0.0015 * W)
    edge = smoothstep(edge, 0.25, 0.6)
    out = screen(out, col('#f1ebff') * (edge[..., None] * 0.92))
    halo = blur(edge, 0.02 * W)
    out = screen(out, col('#9b7dff') * (halo[..., None] * 0.65))
    return vignette(out, 0.3)

def style_aurora():
    m = z_mask()
    bg = lin_grad([(0, '#060814'), (1, '#04050c')], 90)
    stars = starfield(120, 33, size_range=(0.7, 2.0), bright=(0.2, 0.9))
    stars = blur(stars, 0.8 * SS)
    bg = screen(bg, col('#cfd8ff') * (stars[..., None] * 0.7))
    bg = screen(bg, col('#27ffb0') * (np.array([np.clip(1 - np.abs(uy - (0.30 + 0.10 * np.sin(ux * 2 * np.pi * 1.6 + 0.4))) / 0.13, 0, 1) ** 2 * (0.5 + 0.5 * np.sin(ux * 2 * np.pi * 2.3))], dtype=np.float32).reshape(W, W)[..., None] * 0.55))
    bg = screen(bg, col('#3aa0ff') * (np.array([np.clip(1 - np.abs(uy - (0.22 + 0.09 * np.sin(ux * 2 * np.pi * 1.2 + 1.9))) / 0.12, 0, 1) ** 2 * (0.45 + 0.55 * np.sin(ux * 2 * np.pi * 1.9 + 0.8))], dtype=np.float32).reshape(W, W)[..., None] * 0.45))
    bg = screen(bg, col('#c45cff') * (np.array([np.clip(1 - np.abs(uy - (0.80 + 0.08 * np.sin(ux * 2 * np.pi * 1.4 + 2.7))) / 0.11, 0, 1) ** 2 * (0.5 + 0.5 * np.sin(ux * 2 * np.pi * 2.1 + 0.3))], dtype=np.float32).reshape(W, W)[..., None] * 0.55))
    bg = screen(bg, col('#ff6fb5') * (np.array([np.clip(1 - np.abs(uy - (0.88 + 0.06 * np.sin(ux * 2 * np.pi * 1.8 + 4.0))) / 0.09, 0, 1) ** 2 * (0.4 + 0.6 * np.sin(ux * 2 * np.pi * 1.5 + 1.2))], dtype=np.float32).reshape(W, W)[..., None] * 0.35))
    bg = blur_rgb(bg, 0.007 * W)
    sh = shadow(m, 0.0, 0.02, 0.04 * W)
    bg = bg * (1 - sh[..., None] * 0.55)
    bg = screen(bg, col('#7fe8ff') * (blur(m, 0.09 * W)[..., None] * 0.22))
    zf = lin_grad([(0, '#ffffff'), (0.55, '#f2f7ff'), (1, '#d5e4ff')], 80)
    out = over(bg, zf, m)
    return vignette(out, 0.30)

STYLES = {
    'AyuZMidnight': style_midnight,
    'AyuZNeon': style_neon,
    'AyuZPaper': style_paper,
    'AyuZTerminal': style_terminal,
    'AyuZGold': style_gold,
    'AyuZGlass': style_glass,
    'AyuZPixel': style_pixel,
    'AyuZEmber': style_ember,
    'AyuZGhost': style_ghost,
    'AyuZAurora': style_aurora,
}

ZGRAM_ICONS = list(STYLES)
ICONS_JSON = Path('Swiftgram/AyuBranding/icons.json')


def jpeg_bytes(im, quality=93):
    buffer = io.BytesIO()
    im.convert('RGB').save(buffer, 'JPEG', quality=quality, optimize=True)
    return buffer.getvalue()


def main(argv):
    preview = None
    if '--preview' in argv:
        preview = Path(argv[argv.index('--preview') + 1])
        preview.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).resolve().parents[1] / ICONS_JSON
    data = json.loads(source.read_text(encoding='utf-8'))
    entries = {}
    for name in ZGRAM_ICONS:
        im = finish(STYLES[name]())
        if preview is not None:
            im.save(preview / (name + '.png'))
        encoded = base64.b64encode(jpeg_bytes(im)).decode('ascii')
        entries[name] = encoded
        print('{:16} {:4} KB'.format(name, len(encoded) * 3 // 4 // 1024))
    ordered = {}
    for key, value in data.items():
        if key in entries:
            continue
        ordered[key] = value
        if key == 'AyuClassic':
            ordered.update(entries)
    for name in ZGRAM_ICONS:
        ordered.setdefault(name, entries[name])
    source.write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print('updated', source.relative_to(Path(__file__).resolve().parents[1]))


if __name__ == '__main__':
    main(sys.argv[1:])
