"""Seamless periwinkle floral print (white 4-petal sprigs + dashes), matched to the pouch fabric.
Tile = 8 cm of fabric. Output: blender/tex/print.png (2048 px) and a bump map."""
import math, random
from PIL import Image, ImageDraw, ImageFilter

S = 4096                      # draw at 2x, downsample for antialiasing
PX_CM = S / 8.0
BG = (111, 143, 211)          # periwinkle base (sampled from photos, lifted to lit value)
INK = (246, 246, 243)         # off-white print
rng = random.Random(11)

img = Image.new("RGB", (S, S), BG)
d = ImageDraw.Draw(img)

def teardrop(cx, cy, ang, length, width):
    pts = []
    for i in range(40):
        t = i / 39 * math.pi
        # tip at origin, round end at +length
        r = math.sin(t)
        x = (1 - math.cos(t)) / 2 * length
        y = r * width / 2 * (x / length) ** 0.6
        pts.append((x, y))
    pts += [(x, -y) for x, y in reversed(pts)]
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]

def wrapped(draw_fn, x, y):
    for ox in (-S, 0, S):
        for oy in (-S, 0, S):
            draw_fn(x + ox, y + oy)

# Poisson-ish placement with toroidal distance
def place(n, min_d, existing):
    out = []
    tries = 0
    while len(out) < n and tries < 20000:
        tries += 1
        x, y = rng.uniform(0, S), rng.uniform(0, S)
        ok = True
        for (px, py) in existing + out:
            dx = min(abs(x - px), S - abs(x - px)); dy = min(abs(y - py), S - abs(y - py))
            if dx * dx + dy * dy < min_d * min_d:
                ok = False; break
        if ok:
            out.append((x, y))
    return out

sprigs = place(26, 1.35 * PX_CM, [])
for (x, y) in sprigs:
    base = rng.uniform(0, 2 * math.pi)
    k = rng.choice([3, 4, 4, 4])
    L = rng.uniform(0.42, 0.55) * PX_CM
    W = L * rng.uniform(0.62, 0.78)
    def draw(cx, cy, base=base, k=k, L=L, W=W):
        for j in range(k):
            a = base + j * (2 * math.pi / 4) + rng.uniform(-0.25, 0.25)
            d.polygon(teardrop(cx, cy, a, L * rng.uniform(0.85, 1.1), W), fill=INK)
        r = 0.05 * PX_CM
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=INK)
    wrapped(draw, x, y)

dashes = place(140, 0.42 * PX_CM, sprigs)
for (x, y) in dashes:
    a = rng.uniform(0, math.pi)
    ln = rng.uniform(0.14, 0.3) * PX_CM
    w = rng.uniform(0.045, 0.07) * PX_CM
    def draw(cx, cy, a=a, ln=ln, w=w):
        dx, dy = math.cos(a) * ln / 2, math.sin(a) * ln / 2
        d.line([cx - dx, cy - dy, cx + dx, cy + dy], fill=INK, width=int(w))
        for ex, ey in ((cx - dx, cy - dy), (cx + dx, cy + dy)):
            d.ellipse([ex - w / 2, ey - w / 2, ex + w / 2, ey + w / 2], fill=INK)
    wrapped(draw, x, y)

out = img.resize((2048, 2048), Image.LANCZOS)
out.save("blender/tex/print.png")
# bump: ink sits slightly raised; plus fine weave noise added in shader
out.convert("L").filter(ImageFilter.GaussianBlur(1.2)).save("blender/tex/print_bump.png")
print("ok")
