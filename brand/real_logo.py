"""Use the company's own logo file, decoded and reframed. No depiction is invented."""
import struct, zlib, math, json

def decode_png(path):
    d = open(path, "rb").read()
    assert d[:8] == b"\x89PNG\r\n\x1a\n"
    i, idat, meta = 8, b"", None
    while i < len(d):
        ln = struct.unpack(">I", d[i:i + 4])[0]
        tag, body = d[i + 4:i + 8], d[i + 8:i + 8 + ln]
        if tag == b"IHDR":
            meta = struct.unpack(">IIBBBBB", body)
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break
        i += 12 + ln
    w, h, bd, ct, _, _, inter = meta
    assert bd == 8 and ct in (2, 6) and inter == 0, meta
    ch = 4 if ct == 6 else 3
    raw = zlib.decompress(idat)
    stride = w * ch
    out = bytearray(w * h * ch)
    prev = bytearray(stride)
    pos = 0
    for y in range(h):
        f = raw[pos]; pos += 1
        line = bytearray(raw[pos:pos + stride]); pos += stride
        if f == 1:
            for x in range(ch, stride):
                line[x] = (line[x] + line[x - ch]) & 0xFF
        elif f == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 0xFF
        elif f == 3:
            for x in range(stride):
                a = line[x - ch] if x >= ch else 0
                line[x] = (line[x] + ((a + prev[x]) >> 1)) & 0xFF
        elif f == 4:
            for x in range(stride):
                a = line[x - ch] if x >= ch else 0
                b = prev[x]
                c = prev[x - ch] if x >= ch else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 0xFF
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return w, h, ch, out

def analyse(w, h, ch, px):
    def at(x, y):
        i = (y * w + x) * ch
        return px[i], px[i + 1], px[i + 2], (px[i + 3] if ch == 4 else 255)
    corners = [at(0, 0), at(w - 1, 0), at(0, h - 1), at(w - 1, h - 1)]
    bg = tuple(sorted(c[:3] for c in corners)[1])  # median corner colour
    minx, miny, maxx, maxy = w, h, -1, -1
    counts = {}
    for y in range(h):
        for x in range(w):
            r, g, b, a = at(x, y)
            if a > 8 and (abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 40):
                minx, miny = min(minx, x), min(miny, y)
                maxx, maxy = max(maxx, x), max(maxy, y)
                key = (r // 32 * 32, g // 32 * 32, b // 32 * 32)
                counts[key] = counts.get(key, 0) + 1
    return bg, (minx, miny, maxx, maxy), sorted(counts.items(), key=lambda kv: -kv[1])[:5]

def compose_square(w, h, ch, px, box, bg, side=1024, pad=0.09):
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    inner = int(side * (1 - 2 * pad))
    scale = min(inner / bw, inner / bh)
    tw, th = max(1, int(bw * scale)), max(1, int(bh * scale))
    ox, oy = (side - tw) // 2, (side - th) // 2
    out = bytearray(side * side * 3)
    for i in range(0, len(out), 3):
        out[i:i + 3] = bytes(bg)
    for ty in range(th):
        sy0 = y0 + int(ty / scale); sy1 = min(y1 + 1, y0 + max(int((ty + 1) / scale), int(ty / scale) + 1))
        for tx in range(tw):
            sx0 = x0 + int(tx / scale); sx1 = min(x1 + 1, x0 + max(int((tx + 1) / scale), int(tx / scale) + 1))
            r = g = b = a = 0; n = 0
            for sy in range(sy0, sy1):
                for sx in range(sx0, sx1):
                    i = (sy * w + sx) * ch
                    pa = px[i + 3] if ch == 4 else 255
                    r += px[i] * pa; g += px[i + 1] * pa; b += px[i + 2] * pa; a += pa; n += 1
            j = ((oy + ty) * side + (ox + tx)) * 3
            if a == 0 or n == 0:
                out[j:j + 3] = bytes(bg); continue
            cr, cg, cb = r / a, g / a, b / a
            cov = a / (n * 255)
            out[j] = int(cr * cov + bg[0] * (1 - cov))
            out[j + 1] = int(cg * cov + bg[1] * (1 - cov))
            out[j + 2] = int(cb * cov + bg[2] * (1 - cov))
    return side, side, 3, out

def write_rgb_png(path, w, h, px):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += px[y * w * 3:(y + 1) * w * 3]
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    open(path, "wb").write(png)
    return len(png)

if __name__ == "__main__":
    w, h, ch, px = decode_png("/workspace/project/assets/swishrjobs-logo.png")
    bg, box, top = analyse(w, h, ch, px)
    print(f"source {w}x{h} ch={ch}  ground={bg}  content box={box}")
    print("dominant colours (quantised):", top)
    sw, sh, sch, spx = compose_square(w, h, ch, px, box, bg)
    n = write_rgb_png("/tmp/brand/logo-square-1024.png", sw, sh, spx)
    print("wrote logo-square-1024.png", n // 1024, "KB")
    json.dump({"ground": bg, "box": box}, open("/tmp/brand/logo_meta.json", "w"))
