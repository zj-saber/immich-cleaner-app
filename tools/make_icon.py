"""Generates icon.ico (no dependencies). Run: py tools/make_icon.py"""
import math
import os
import struct
import zlib


def render(n):
    px = []
    r = n * 0.2
    for y in range(n):
        row = []
        for x in range(n):
            # rounded square mask
            dx = max(r - x, 0, x - (n - 1 - r)); dy = max(r - y, 0, y - (n - 1 - r))
            d = math.hypot(dx, dy)
            a = 255 if d <= r - 1 else (0 if d >= r else int(255 * (r - d)))
            if not a:
                row.append((0, 0, 0, 0)); continue
            t = y / n
            col = (int(70 + 40 * t), int(130 + 20 * t), 255)          # blue gradient
            u, v = x / n, y / n
            # mountains
            if v > 0.72 - 0.35 * max(0, 1 - abs(u - 0.38) / 0.28) and v < 0.8 and 0.12 < u < 0.88:
                col = (240, 245, 255)
            if v > 0.72 - 0.22 * max(0, 1 - abs(u - 0.68) / 0.2) and v < 0.8 and 0.12 < u < 0.88:
                col = (205, 220, 255)
            # sun
            if math.hypot(u - 0.7, v - 0.3) < 0.09:
                col = (255, 214, 90)
            # sparkle (the "clean" part)
            if abs(u - 0.26) + abs(v - 0.27) * 3 < 0.06 or abs(u - 0.26) * 3 + abs(v - 0.27) < 0.06:
                col = (255, 255, 255)
            row.append(col + (a,))
        px.append(row)
    raw = b"".join(b"\x00" + bytes(c for p in row for c in p) for row in px)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


sizes = [16, 24, 32, 48, 64, 128, 256]
pngs = [render(s) for s in sizes]
out = struct.pack("<HHH", 0, 1, len(sizes))
off = 6 + 16 * len(sizes)
for s, p in zip(sizes, pngs):
    out += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(p), off)
    off += len(p)
out += b"".join(pngs)
path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "icon.ico")
with open(path, "wb") as f:
    f.write(out)
print("wrote", path)
