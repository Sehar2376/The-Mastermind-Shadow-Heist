"""Dev tool: generate the original UI backgrounds and level textures (procedural, no outside images).
Needs numpy + Pillow (dev only; the game just loads the PNGs). Run: python scripts/make_ui_art.py"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
OUT = Path(__file__).resolve().parents[1] / 'assets' / 'ui'
OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)

def noise(h, w, scale):
    small = rng.random((max(2, h // scale), max(2, w // scale)))
    return np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), dtype=np.float32) / 255

def vignette(h, w, strength=1.3):
    y, x = np.mgrid[0:h, 0:w]; d = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2)
    return np.clip(1 - (d / 1.45) ** 2 * strength, 0, 1)

def save(arr, name):
    Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8)).save(OUT / name); print('art', name)

def background(name, base, glow, w=1600, h=900, scan=True, grain=0.05):
    n = noise(h, w, 180) * 0.6 + noise(h, w, 40) * 0.3 + noise(h, w, 6) * 0.1
    v = vignette(h, w)
    img = np.zeros((h, w, 3), np.float32)
    for c in range(3):
        img[..., c] = base[c] + glow[c] * (n ** 2.2) * v
    y = np.arange(h)[:, None]
    if scan: img *= (0.92 + 0.08 * (np.sin(y * np.pi / 2) ** 2))[..., None]
    img += (rng.random((h, w, 1)) - 0.5) * grain
    img *= v[..., None] * 0.85 + 0.15
    save(img, name)

background('bg_main.png', (0.02, 0.0, 0.0), (0.55, 0.03, 0.03))
background('bg_story.png', (0.03, 0.01, 0.01), (0.32, 0.05, 0.04))
background('bg_flashback.png', (0.05, 0.03, 0.02), (0.42, 0.28, 0.18), scan=False, grain=0.09)
background('bg_puzzle.png', (0.0, 0.0, 0.01), (0.45, 0.02, 0.05))

def tile_concrete(name, tint, s=256):
    n = noise(s, s, 64) * 0.5 + noise(s, s, 16) * 0.3 + noise(s, s, 3) * 0.2
    img = np.stack([n * tint[0], n * tint[1], n * tint[2]], -1) + 0.06
    img[:6, :, :] *= 0.55; img[:, :6, :] *= 0.55  # panel seams
    stain = noise(s, s, 90); img[..., 0] += (stain > 0.72) * 0.06
    save(np.clip(img, 0, 1), name)

tile_concrete('tex_wall.png', (0.42, 0.40, 0.40))
def tile_floor(name, s=256):
    n = noise(s, s, 32) * 0.4 + noise(s, s, 4) * 0.2
    img = np.stack([n * 0.30, n * 0.30, n * 0.32], -1) + 0.10
    g = 64
    for k in range(0, s, g): img[k:k + 3, :, :] = 0.04; img[:, k:k + 3, :] = 0.04
    for yy in range(8, s, g):  # rivets
        for xx in range(8, s, g): img[yy:yy + 4, xx:xx + 4, :] = 0.45
    save(np.clip(img, 0, 1), name)
tile_floor('tex_floor.png')
# red hazard stripe for the exit pad
s = 128; y, x = np.mgrid[0:s, 0:s]; band = ((x + y) // 16) % 2
save(np.stack([0.55 + band * 0.35, band * 0.05, band * 0.03], -1).astype(np.float32), 'tex_hazard.png')
# soft round glow (lights, pickups), with alpha
g = np.clip(1 - np.sqrt(((x - 64) / 64) ** 2 + ((y - 64) / 64) ** 2), 0, 1) ** 2
Image.fromarray((np.stack([g, g * 0.1, g * 0.08, g], -1) * 255).astype(np.uint8), 'RGBA').save(OUT / 'glow_red.png'); print('art glow_red.png')

# ---- silhouettes for speakers whose face must stay hidden (the radio voice) or who have no approved model yet
from PIL import ImageDraw
def silhouette(name, female=False, radio=False, s=512):
    img = Image.new('RGB', (s, s), (14, 3, 4)); d = ImageDraw.Draw(img)
    glow = Image.new('L', (s, s), 0); g = ImageDraw.Draw(glow)
    head = (s * 0.34, s * 0.16, s * 0.66, s * 0.52)
    body = [(s * 0.12, s), (s * 0.20, s * 0.70), (s * 0.40, s * 0.60), (s * 0.60, s * 0.60), (s * 0.80, s * 0.70), (s * 0.88, s)]
    for shape in ('glow', 'fill'):
        dd, col = (g, 255) if shape == 'glow' else (d, (4, 1, 1))
        grow = 10 if shape == 'glow' else 0
        dd.ellipse((head[0] - grow, head[1] - grow, head[2] + grow, head[3] + grow), fill=col)
        dd.polygon([(x + (grow if x > s / 2 else -grow), y - grow) for x, y in body], fill=col)
        if female:
            dd.polygon([(s * 0.31 - grow, s * 0.30), (s * 0.69 + grow, s * 0.30), (s * 0.74 + grow, s * 0.66), (s * 0.26 - grow, s * 0.66)], fill=col)
        dd.rectangle((s * 0.45 - grow, s * 0.48, s * 0.55 + grow, s * 0.62), fill=col)
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    red = Image.new('RGB', (s, s), (170, 18, 16))
    base = Image.composite(red, img, glow.point(lambda v: int(v * 0.55)))
    # draw the dark figure again on top so only the rim glows
    mask = Image.new('L', (s, s), 0); m = ImageDraw.Draw(mask)
    m.ellipse(head, fill=255); m.polygon(body, fill=255); m.rectangle((s * 0.45, s * 0.48, s * 0.55, s * 0.62), fill=255)
    if female: m.polygon([(s * 0.31, s * 0.30), (s * 0.69, s * 0.30), (s * 0.74, s * 0.66), (s * 0.26, s * 0.66)], fill=255)
    base = Image.composite(Image.new('RGB', (s, s), (6, 1, 2)), base, mask)
    if radio:  # faint radio static lines across the picture
        a = np.asarray(base).astype(np.float32)
        a += (rng.random((s, s, 1)) - 0.5) * 18
        a[::4] *= 0.8
        base = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    base.save(OUT / 'portraits' / name); print('art', name)
(OUT / 'portraits').mkdir(exist_ok=True)
silhouette('silhouette_radio.png', radio=True)
silhouette('silhouette_rourke.png', female=True)
