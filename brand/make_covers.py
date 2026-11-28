"""16:10 service covers for the WURK storefront (1600x1000), plus a 1024 PFP.

Same measured palette as the icons. Each cover is a navy ground, the service pictogram on the
left and a 'deliverable' card on the right, with the green brand swish along the bottom. No text:
the store crops 16:10 and the guidance is to keep small type out of a thumbnail.
"""
import struct, zlib, math, os, sys
import make_icons as mi

W, H = 1600, 1000

class Cover:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 4)

    def _blend(self, x, y, rgb, a):
        if a <= 0 or x < 0 or y < 0 or x >= self.w or y >= self.h or rgb is None:
            return
        i = (y * self.w + x) * 4
        p = self.px
        sa = min(1.0, a)
        da = p[i + 3] / 255
        oa = sa + da * (1 - sa)
        if oa <= 0:
            return
        for c in range(3):
            p[i + c] = int((rgb[c] * sa + p[i + c] * da * (1 - sa)) / oa)
        p[i + 3] = int(oa * 255)

    def ground(self):
        w, h = self.w, self.h
        cx, cy = w * 0.30, h * 0.22
        maxd = math.hypot(w, h) * 0.62
        for y in range(h):
            dy = y - cy
            row = bytearray()
            for x in range(w):
                d = math.hypot(x - cx, dy) / maxd
                lift = max(0.0, 1.0 - d) ** 2 * 0.32
                row += bytes((int(mi.INK[0] + (0x1b - mi.INK[0]) * lift),
                              int(mi.INK[1] + (0x22 - mi.INK[1]) * lift),
                              int(mi.INK[2] + (0x33 - mi.INK[2]) * lift), 255))
            self.px[y * w * 4:(y + 1) * w * 4] = row

    def rr(self, x, y, w, h, r, rgb, a=1.0, stroke=0):
        r = min(r, w / 2, h / 2)
        for yy in range(int(y - stroke - 1), int(math.ceil(y + h + stroke + 1))):
            for xx in range(int(x - stroke - 1), int(math.ceil(x + w + stroke + 1))):
                px, py = xx + 0.5, yy + 0.5
                dx = max(x + r - px, 0, px - (x + w - r))
                dy = max(y + r - py, 0, py - (y + h - r))
                inside = (dx and dy and math.hypot(dx, dy) <= r) or (x <= px <= x + w and y <= py <= y + h)
                if not inside:
                    continue
                if stroke:
                    ix = max(x + stroke + r - px, 0, px - (x + w - stroke - r))
                    iy = max(y + stroke + r - py, 0, py - (y + h - stroke - r))
                    if (ix and iy and math.hypot(ix, iy) <= max(r - stroke, 0)) or (
                            x + stroke <= px <= x + w - stroke and y + stroke <= py <= y + h - stroke):
                        continue
                self._blend(xx, yy, rgb, a)

    def disc(self, cx, cy, r, rgb, a=1.0, hole=0.0):
        for yy in range(int(cy - r - 1), int(math.ceil(cy + r + 1))):
            for xx in range(int(cx - r - 1), int(math.ceil(cx + r + 1))):
                d = math.hypot(xx + 0.5 - cx, yy + 0.5 - cy)
                if d <= r and d >= hole:
                    edge = min(1.0, r - d + 0.5)
                    if hole:
                        edge = min(edge, d - hole + 0.5)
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
                    best = min(best, math.hypot(px - (ax + t * vx), py - (ay + t * vy)))
                if best <= width / 2:
                    self._blend(xx, yy, rgb, a * min(1.0, width / 2 - best + 0.5))

    def swish(self, y=0.905, a=0.95, width=None):
        width = width or self.h * 0.055
        pts = [(p[0] * self.w, p[1] * self.h) for p in
               ((0.05, y), (0.30, y + 0.022), (0.58, y + 0.012), (0.80, y - 0.020), (0.95, y - 0.045))]
        self.band(pts, width, mi.ACCENT, a)

    def card(self, x, y, w, h, rows=4):
        """The deliverable: a soft panel with content bars and a green result badge."""
        self.rr(x, y, w, h, 28, mi.LIGHT, 0.10)
        self.rr(x, y, w, h, 28, mi.LIGHT, 0.55, stroke=3)
        pad = w * 0.075
        top, bottom = y + h * 0.16, y + h * 0.80
        step = (bottom - top) / max(rows - 1, 1)
        for i in range(rows):
            ry = top + i * step
            length = w * (0.62 if i % 3 else 0.44)
            colour = mi.ACCENT if i == 0 else mi.LIGHT
            self.rr(x + pad, ry, length, h * 0.05, h * 0.026, colour, 0.60 if i else 0.95)
        self.disc(x + w - pad * 0.75, y + h * 0.87, h * 0.075, mi.ACCENT, 0.95)

    def glyph(self, fn):
        """Run an icon glyph function against this canvas, centred in the left half."""
        # The icon functions are written in fractions of the module's N; redirect N and size.
        old_n, old_size = mi.N, None
        mi.N = 1.0
        try:
            fn(self)
        finally:
            mi.N = old_n

def grid(c, x, y, w, h, rows, cols, colour, gap, a=0.95):
    cw = (w - gap * (cols - 1)) / cols
    ch = (h - gap * (rows - 1)) / rows
    for r in range(rows):
        for k in range(cols):
            c.rr(x + k * (cw + gap), y + r * (ch + gap), cw, ch, 10, colour, a)

def braces(c, cx, cy, s, colour, width):
    left = [(cx - 0.30*s, cy - 0.62*s), (cx - 0.46*s, cy - 0.52*s), (cx - 0.46*s, cy - 0.12*s),
            (cx - 0.60*s, cy), (cx - 0.46*s, cy + 0.12*s), (cx - 0.46*s, cy + 0.52*s),
            (cx - 0.30*s, cy + 0.62*s)]
    c.band(left, width, colour, 0.95)
    c.band([(2*cx - p[0], p[1]) for p in left], width, colour, 0.95)

def tick(c, cx, cy, s, width):
    c.band([(cx - 0.34*s, cy + 0.02*s), (cx - 0.08*s, cy + 0.30*s), (cx + 0.38*s, cy - 0.28*s)], width, mi.ACCENT, 1.0)

def arrow(c, x0, x1, cy, width, colour):
    c.band([(x0, cy), (x1 - 0.05*(x1-x0), cy)], width, colour, 0.95)
    c.band([(x1 - 26, cy - 24), (x1, cy), (x1 - 26, cy + 24)], width, colour, 0.95)

def glyph(c, kind, ox, oy, s):
    """Pictogram for one service, drawn with Cover primitives. (ox, oy) is the top-left, s the size."""
    if kind == "csv-to-json":
        grid(c, ox, oy + 0.18*s, 0.34*s, 0.62*s, 3, 3, mi.LIGHT, 12)
        arrow(c, ox + 0.40*s, ox + 0.62*s, oy + 0.49*s, 12, mi.ACCENT)
        braces(c, ox + 0.83*s, oy + 0.49*s, 0.30*s, mi.LIGHT, 16)
    elif kind == "json-to-csv":
        braces(c, ox + 0.17*s, oy + 0.49*s, 0.30*s, mi.LIGHT, 16)
        arrow(c, ox + 0.38*s, ox + 0.60*s, oy + 0.49*s, 12, mi.ACCENT)
        grid(c, ox + 0.66*s, oy + 0.18*s, 0.34*s, 0.62*s, 3, 3, mi.LIGHT, 12)
    elif kind == "csv-validate":
        grid(c, ox + 0.04*s, oy + 0.10*s, 0.56*s, 0.78*s, 3, 3, mi.LIGHT, 12)
        c.disc(ox + 0.78*s, oy + 0.70*s, 0.24*s, mi.ACCENT, 0.18)
        tick(c, ox + 0.78*s, oy + 0.70*s, 0.36*s, 18)
    elif kind == "json-schema":
        braces(c, ox + 0.50*s, oy + 0.49*s, 0.56*s, mi.LIGHT, 20)
        tick(c, ox + 0.50*s, oy + 0.48*s, 0.46*s, 22)
    elif kind == "python-tool":
        c.rr(ox + 0.06*s, oy + 0.22*s, 0.88*s, 0.54*s, 30, mi.LIGHT, 0.92, stroke=8)
        c.band([(ox + 0.22*s, oy + 0.36*s), (ox + 0.40*s, oy + 0.49*s), (ox + 0.22*s, oy + 0.62*s)], 16, mi.ACCENT, 1.0)
        c.band([(ox + 0.52*s, oy + 0.62*s), (ox + 0.76*s, oy + 0.62*s)], 16, mi.LIGHT, 1.0)
    elif kind == "openapi-docs":
        c.rr(ox + 0.16*s, oy + 0.06*s, 0.62*s, 0.86*s, 24, mi.LIGHT, 0.94)
        for i, w in enumerate((0.38, 0.30, 0.34)):
            c.rr(ox + 0.24*s, oy + (0.20 + i*0.13)*s, w*s, 16, 8, mi.INK, 0.85)
        c.rr(ox + 0.62*s, oy + 0.66*s, 0.26*s, 0.18*s, 12, mi.ACCENT, 1.0)
    elif kind == "diff-review":
        c.rr(ox + 0.04*s, oy + 0.24*s, 0.56*s, 0.12*s, 12, mi.LIGHT, 0.92)
        c.rr(ox + 0.04*s, oy + 0.46*s, 0.42*s, 0.12*s, 12, mi.ACCENT, 0.95)
        c.band([(ox + 0.72*s, oy + 0.30*s), (ox + 0.96*s, oy + 0.30*s)], 14, mi.ACCENT, 1)
        c.band([(ox + 0.84*s, oy + 0.18*s), (ox + 0.84*s, oy + 0.42*s)], 14, mi.ACCENT, 1)
        c.band([(ox + 0.72*s, oy + 0.60*s), (ox + 0.96*s, oy + 0.60*s)], 14, mi.DIM, 1)
    elif kind == "research-brief":
        for x in (0.26, 0.62):
            c.disc(ox + x*s, oy + 0.34*s, 0.14*s, mi.LIGHT, 0.95)
            c.rr(ox + (x - 0.06)*s, oy + 0.34*s, 0.12*s, 0.34*s, 8, mi.INK, 1.0)
    elif kind == "payment-verify":
        c.disc(ox + 0.50*s, oy + 0.49*s, 0.34*s, mi.LIGHT, 0.94, hole=0.265*s)
        tick(c, ox + 0.50*s, oy + 0.48*s, 0.38*s, 20)

def cover(icon_name, rows=4):
    c = Cover(W, H)
    c.ground()
    glyph(c, icon_name, 110, 210, 470)
    c.card(760, 250, 690, 440, rows=rows)
    c.swish()
    return c

def write_png(path, c):
    w, h = c.w, c.h
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += c.px[y * w * 4:(y + 1) * w * 4]
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    open(path, "wb").write(png)
    return len(png)

COVERS = {
    "csv-to-json": ("csv-to-json", 4),
    "json-to-csv": ("json-to-csv", 3),
    "csv-validate": ("csv-validate", 5),
    "json-schema": ("json-schema", 3),
    "python-tool": ("python-tool", 4),
    "openapi-docs": ("openapi-docs", 6),
    "diff-review": ("diff-review", 2),
    "research-brief": ("research-brief", 4),
    "payment-verify": ("payment-verify", 3),
}

if __name__ == "__main__":
    os.makedirs("covers", exist_ok=True)
    for name, (icon, rows) in COVERS.items():
        n = write_png(f"covers/{name}.png", cover(icon, rows))
        print(f"{name:15} {n//1024:5} KB")
