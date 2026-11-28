"""Brand thumbnails for the storefront, drawn in code: navy ground, green swish, light pictogram.

The palette is the company's measured one (docs/BRAND_ASSETS.md): ink #001020, accent #00b050,
light #f0f0f0. Rendered at 2x and box-downsampled for clean edges, written as PNG with zlib.
"""
import struct, zlib, math

SS = 2                 # supersampling factor
SIZE = 512
N = SIZE * SS
INK = (0x00, 0x10, 0x20)
ACCENT = (0x00, 0xb0, 0x50)
LIGHT = (0xf0, 0xf0, 0xf0)
DIM = (0x8f, 0xa6, 0xb8)

class Canvas:
    def __init__(self, size=N):
        self.size = size
        self.px = bytearray(size * size * 4)

    def _blend(self, x, y, rgb, a):
        if a <= 0 or x < 0 or y < 0 or x >= self.size or y >= self.size:
            return
        i = (y * self.size + x) * 4
        p = self.px
        sa = a if a <= 1 else 1
        da = p[i + 3] / 255
        oa = sa + da * (1 - sa)
        if oa <= 0:
            return
        for c in range(3):
            p[i + c] = int((rgb[c] * sa + p[i + c] * da * (1 - sa)) / oa)
        p[i + 3] = int(oa * 255)

    def background(self):
        cx, cy = self.size * 0.32, self.size * 0.26
        maxd = math.hypot(self.size, self.size) * 0.62
        for y in range(self.size):
            for x in range(self.size):
                d = math.hypot(x - cx, y - cy) / maxd
                lift = max(0.0, 1.0 - d) ** 2 * 0.30
                rgb = tuple(int(INK[c] + (0x1b - INK[c]) * lift) for c in range(3))
                i = (y * self.size + x) * 4
                self.px[i:i + 4] = bytes(rgb + (255,))

    def round_rect(self, x, y, w, h, r, rgb, a=1.0, stroke=0):
        r = min(r, w / 2, h / 2)
        for yy in range(int(y - stroke), int(math.ceil(y + h + stroke))):
            for xx in range(int(x - stroke), int(math.ceil(x + w + stroke))):
                px, py = xx + 0.5, yy + 0.5
                dx = max(x + r - px, 0, px - (x + w - r))
                dy = max(y + r - py, 0, py - (y + h - r))
                inside = dx and dy and math.hypot(dx, dy) <= r or (x <= px <= x + w and y <= py <= y + h)
                if not inside:
                    continue
                if stroke:
                    inner_x = max(x + stroke + r - px, 0, px - (x + w - stroke - r))
                    inner_y = max(y + stroke + r - py, 0, py - (y + h - stroke - r))
                    inside_inner = (inner_x and inner_y and math.hypot(inner_x, inner_y) <= max(r - stroke, 0)) or (
                        x + stroke <= px <= x + w - stroke and y + stroke <= py <= y + h - stroke)
                    if inside_inner:
                        continue
                self._blend(xx, yy, rgb, a)

    def disc(self, cx, cy, r, rgb, a=1.0, hole=0.0):
        for yy in range(int(cy - r - 1), int(math.ceil(cy + r + 1))):
            for xx in range(int(cx - r - 1), int(math.ceil(cx + r + 1))):
                d = math.hypot(xx + 0.5 - cx, yy + 0.5 - cy)
                if d <= r and d >= hole:
                    edge = min(1.0, r - d + 0.5) if hole == 0 else min(1.0, r - d + 0.5, d - hole + 0.5)
                    self._blend(xx, yy, rgb, a * max(0.0, edge))

    def band(self, pts, width, rgb, a=1.0):
        x0 = min(p[0] for p in pts) - width
        x1 = max(p[0] for p in pts) + width
        y0 = min(p[1] for p in pts) - width
        y1 = max(p[1] for p in pts) + width
        for yy in range(int(y0), int(math.ceil(y1))):
            for xx in range(int(x0), int(math.ceil(x1))):
                px, py = xx + 0.5, yy + 0.5
                best = 1e9
                for i in range(len(pts) - 1):
                    ax, ay = pts[i]
                    bx, by = pts[i + 1]
                    vx, vy = bx - ax, by - ay
                    L2 = vx * vx + vy * vy
                    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L2))
                    d = math.hypot(px - (ax + t * vx), py - (ay + t * vy))
                    best = min(best, d)
                if best <= width / 2:
                    self._blend(xx, yy, rgb, a * min(1.0, width / 2 - best + 0.5))

    def swish(self, a=0.9):
        # The brand gesture: a green ribbon sweeping under the mark.
        pts = [(0.14, 0.86), (0.32, 0.905), (0.56, 0.895), (0.78, 0.845), (0.90, 0.79)]
        self.band([(p[0] * self.size, p[1] * self.size) for p in pts], 34 * SS, ACCENT, a)

    def downsample(self):
        out = bytearray(SIZE * SIZE * 4)
        n = SS * SS
        for y in range(SIZE):
            for x in range(SIZE):
                r = g = b = al = 0
                for dy in range(SS):
                    for dx in range(SS):
                        i = ((y * SS + dy) * self.size + (x * SS + dx)) * 4
                        r += self.px[i]; g += self.px[i + 1]; b += self.px[i + 2]; al += self.px[i + 3]
                j = (y * SIZE + x) * 4
                out[j:j + 4] = bytes((r // n, g // n, b // n, al // n))
        return out

def write_png(path, rgba, size=SIZE):
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        raw += rgba[y * size * 4:(y + 1) * size * 4]
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    open(path, "wb").write(png)
    return len(png)

def glyph_grid(c, x, y, w, h, rows, cols, colour, gap):
    cw = (w - gap * (cols - 1)) / cols
    ch = (h - gap * (rows - 1)) / rows
    for r in range(rows):
        for k in range(cols):
            c.round_rect(x + k * (cw + gap), y + r * (ch + gap), cw, ch, 6 * SS, colour, 0.95)

def glyph_braces(c, cx, cy, scale, colour, width):
    s = scale
    left = [(cx - 0.30 * s, cy - 0.62 * s), (cx - 0.46 * s, cy - 0.52 * s), (cx - 0.46 * s, cy - 0.12 * s),
            (cx - 0.60 * s, cy), (cx - 0.46 * s, cy + 0.12 * s), (cx - 0.46 * s, cy + 0.52 * s),
            (cx - 0.30 * s, cy + 0.62 * s)]
    right = [(2 * cx - p[0], p[1]) for p in left]
    c.band(left, width, colour, 0.95)
    c.band(right, width, colour, 0.95)

def glyph_check(c, cx, cy, scale, width):
    c.band([(cx - 0.34 * scale, cy + 0.02 * scale), (cx - 0.08 * scale, cy + 0.30 * scale),
            (cx + 0.38 * scale, cy - 0.28 * scale)], width, ACCENT, 1.0)

def glyph_arrow(c, x0, x1, cy, width, colour):
    c.band([(x0, cy), (x1 - 26 * SS, cy)], width, colour, 0.95)
    c.band([(x1 - 44 * SS, cy - 22 * SS), (x1 - 8 * SS, cy), (x1 - 44 * SS, cy + 22 * SS)], width, colour, 0.95)

def base():
    c = Canvas()
    c.background()
    return c

def icon_brand():
    c = base()
    # An S drawn as two rounded strokes, light on the navy ground.
    c.band([(0.66 * N, 0.30 * N), (0.44 * N, 0.215 * N), (0.30 * N, 0.30 * N), (0.335 * N, 0.415 * N),
            (0.53 * N, 0.475 * N), (0.68 * N, 0.55 * N), (0.70 * N, 0.665 * N), (0.55 * N, 0.755 * N),
            (0.34 * N, 0.72 * N)], 34 * SS, LIGHT, 1.0)
    c.swish()
    return c

def icon_csv_to_json():
    c = base()
    glyph_grid(c, 0.10 * N, 0.30 * N, 0.30 * N, 0.30 * N, 3, 3, LIGHT, 8 * SS)
    glyph_arrow(c, 0.44 * N, 0.60 * N, 0.45 * N, 14 * SS, ACCENT)
    glyph_braces(c, 0.76 * N, 0.45 * N, 0.34 * N, LIGHT, 15 * SS)
    c.swish()
    return c

def icon_csv_validate():
    c = base()
    glyph_grid(c, 0.14 * N, 0.22 * N, 0.44 * N, 0.40 * N, 3, 3, LIGHT, 9 * SS)
    c.disc(0.72 * N, 0.66 * N, 0.20 * N, ACCENT, 0.16)
    glyph_check(c, 0.72 * N, 0.66 * N, 0.30 * N, 17 * SS)
    c.swish()
    return c

def icon_json_schema():
    c = base()
    glyph_braces(c, 0.50 * N, 0.45 * N, 0.52 * N, LIGHT, 18 * SS)
    glyph_check(c, 0.50 * N, 0.45 * N, 0.46 * N, 20 * SS)
    c.swish()
    return c

def icon_python_tool():
    c = base()
    c.round_rect(0.14 * N, 0.24 * N, 0.72 * N, 0.42 * N, 26 * SS, None, 0)  # spacing only
    c.round_rect(0.14 * N, 0.24 * N, 0.72 * N, 0.42 * N, 26 * SS, LIGHT, 0.9, stroke=7 * SS)
    c.band([(0.26 * N, 0.34 * N), (0.36 * N, 0.45 * N), (0.26 * N, 0.56 * N)], 15 * SS, ACCENT, 1.0)
    c.band([(0.44 * N, 0.56 * N), (0.64 * N, 0.56 * N)], 15 * SS, LIGHT, 1.0)
    c.swish()
    return c

def icon_openapi():
    c = base()
    c.round_rect(0.20 * N, 0.18 * N, 0.56 * N, 0.58 * N, 20 * SS, LIGHT, 0.92)
    for i, w in enumerate((0.34, 0.26, 0.30)):
        c.round_rect(0.28 * N, (0.30 + i * 0.10) * N, w * N, 16 * SS, 8 * SS, INK, 0.85)
    c.round_rect(0.56 * N, 0.60 * N, 0.24 * N, 0.16 * N, 10 * SS, ACCENT, 1.0)
    c.swish()
    return c

def icon_diff():
    c = base()
    c.round_rect(0.16 * N, 0.26 * N, 0.52 * N, 0.10 * N, 12 * SS, LIGHT, 0.9)
    c.round_rect(0.16 * N, 0.42 * N, 0.40 * N, 0.10 * N, 12 * SS, ACCENT, 0.95)
    c.band([(0.74 * N, 0.31 * N), (0.74 * N, 0.31 * N)], 16 * SS, ACCENT, 1)
    c.band([(0.66 * N, 0.31 * N), (0.82 * N, 0.31 * N)], 12 * SS, ACCENT, 1)
    c.band([(0.66 * N, 0.47 * N), (0.82 * N, 0.47 * N)], 12 * SS, DIM, 1)
    c.swish()
    return c

def icon_research():
    c = base()
    for x in (0.24, 0.60):
        c.disc(x * N, 0.34 * N, 0.13 * N, LIGHT, 0.95)
        c.round_rect((x - 0.055) * N, 0.34 * N, 0.11 * N, 0.30 * N, 6 * SS, INK, 1.0)
    c.swish()
    return c

def icon_payment():
    c = base()
    c.disc(0.50 * N, 0.45 * N, 0.30 * N, LIGHT, 0.92, hole=0.235 * N)
    glyph_check(c, 0.50 * N, 0.44 * N, 0.34 * N, 18 * SS)
    c.swish()
    return c

def icon_json_to_csv():
    c = base()
    glyph_braces(c, 0.26 * N, 0.45 * N, 0.34 * N, LIGHT, 15 * SS)
    glyph_arrow(c, 0.44 * N, 0.60 * N, 0.45 * N, 14 * SS, ACCENT)
    glyph_grid(c, 0.62 * N, 0.30 * N, 0.28 * N, 0.30 * N, 3, 3, LIGHT, 8 * SS)
    c.swish()
    return c

ICONS = {
    "brand": icon_brand,
    "csv-to-json": icon_csv_to_json,
    "csv-validate": icon_csv_validate,
    "json-schema": icon_json_schema,
    "python-tool": icon_python_tool,
    "openapi-docs": icon_openapi,
    "diff-review": icon_diff,
    "research-brief": icon_research,
    "payment-verify": icon_payment,
    "json-to-csv": icon_json_to_csv,
}

if __name__ == "__main__":
    import os, sys
    os.makedirs("out", exist_ok=True)
    for name, fn in ICONS.items():
        c = fn()
        size = write_png(f"out/{name}.png", c.downsample())
        print(f"{name:15} {size//1024:4} KB")
