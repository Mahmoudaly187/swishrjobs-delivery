"""Compose surfaces from the company's own logo mark. Nothing is redrawn."""
import json
from real_logo import decode_png, write_rgb_png

MARK = "/workspace/project/site/assets/swishrjobs-mark-light.png"
INK = (0x00, 0x10, 0x20)

def load_mark():
    w, h, ch, px = decode_png(MARK)
    minx, miny, maxx, maxy = w, h, -1, -1
    for y in range(h):
        for x in range(w):
            if px[(y * w + x) * ch + 3] > 8:
                minx, miny = min(minx, x), min(miny, y)
                maxx, maxy = max(maxx, x), max(maxy, y)
    return w, h, ch, px, (minx, miny, maxx, maxy)

def blit_mark(canvas, cw, ch, cpxx, mark, box, target_w, ox, oy):
    """Box-downscale the trimmed mark to target_w and alpha-composite it at (ox, oy)."""
    w, h, ch, px = mark[0], mark[1], mark[2], mark[3]
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    scale = target_w / bw
    tw, th = int(bw * scale), int(bh * scale)
    for ty in range(th):
        sy0 = y0 + int(ty / scale); sy1 = min(y1 + 1, y0 + max(int((ty + 1) / scale), int(ty / scale) + 1))
        for tx in range(tw):
            sx0 = x0 + int(tx / scale); sx1 = min(x1 + 1, x0 + max(int((tx + 1) / scale), int(tx / scale) + 1))
            r = g = b = a = 0; n = 0
            for sy in range(sy0, sy1):
                for sx in range(sx0, sx1):
                    i = (sy * w + sx) * ch
                    pa = px[i + 3]
                    r += px[i] * pa; g += px[i + 1] * pa; b += px[i + 2] * pa; a += pa; n += 1
            if a == 0 or n == 0:
                continue
            cov = a / (n * 255)
            j = ((oy + ty) * cw + (ox + tx)) * 3
            canvas[j] = int(r / a * cov + canvas[j] * (1 - cov))
            canvas[j + 1] = int(g / a * cov + canvas[j + 1] * (1 - cov))
            canvas[j + 2] = int(b / a * cov + canvas[j + 2] * (1 - cov))
    return tw, th

def navy(w, h):
    return bytearray(bytes(INK) * (w * h))

if __name__ == "__main__":
    mark = load_mark()
    n = 1024
    x0, y0, x1, y1 = mark[4]
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    target_w = int(min(n * 0.78, (n * 0.78) * bw / bh))
    canvas = navy(n, n)
    th_est = int(target_w * bh / bw)
    tw, th = blit_mark(canvas, n, n, None, mark, mark[4], target_w, (n - target_w) // 2, (n - th_est) // 2)
    write_rgb_png("/tmp/brand/pfp-real-1024.png", n, n, canvas)
    print("pfp-real-1024.png written, mark", f"{tw}x{th}")
