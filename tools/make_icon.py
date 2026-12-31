# -*- coding: utf-8 -*-
"""生成 192x192 的 App 图标（纯标准库，不依赖 PIL）：蓝底 + 白色高铁车头 + 钢轨。"""
import math, os, struct, zlib

W = H = 192
px = [[(0, 0, 0, 0)] * W for _ in range(H)]

def blend(x, y, rgb, a=1.0):
    if x < 0 or y < 0 or x >= W or y >= H or a <= 0:
        return
    r, g, b, oa = px[y][x]
    na = a + oa * (1 - a)
    if na <= 0:
        px[y][x] = (0, 0, 0, 0); return
    nr = (rgb[0] * a + r * oa * (1 - a)) / na
    ng = (rgb[1] * a + g * oa * (1 - a)) / na
    nb = (rgb[2] * a + b * oa * (1 - a)) / na
    px[y][x] = (max(0, min(255, int(nr + .5))), max(0, min(255, int(ng + .5))),
                max(0, min(255, int(nb + .5))), max(0, min(255, int(na * 255 + .5))))

def in_rrect(x, y, x0, y0, x1, y1, r):
    if x < x0 or x > x1 or y < y0 or y > y1: return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r + 1e-9

def rrect(x0, y0, x1, y1, r, rgb, a=1.0):
    for y in range(int(y0), int(y1) + 1):
        for x in range(int(x0), int(x1) + 1):
            if in_rrect(x + .5, y + .5, x0, y0, x1, y1, r):
                blend(x, y, rgb, a)

def circle(cx, cy, r, rgb, a=1.0):
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - r) - 1, int(cx + r) + 2):
            if (x + .5 - cx) ** 2 + (y + .5 - cy) ** 2 <= r * r:
                blend(x, y, rgb, a)

def seg(x0, y0, x1, y1, wid, rgb, a=1.0):
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    for y in range(int(min(y0, y1) - wid), int(max(y0, y1) + wid) + 1):
        for x in range(int(min(x0, x1) - wid), int(max(x0, x1) + wid) + 1):
            t = 0 if L2 == 0 else max(0, min(1, ((x + .5 - x0) * dx + (y + .5 - y0) * dy) / L2))
            px_, py_ = x0 + t * dx, y0 + t * dy
            if (x + .5 - px_) ** 2 + (y + .5 - py_) ** 2 <= (wid / 2.0) ** 2:
                blend(x, y, rgb, a)

# 圆角方形底：竖向渐变 蓝
for y in range(H):
    t = y / (H - 1)
    rgb = (int(43 + (23 - 43) * t), int(127 + (95 - 127) * t), int(255 + (224 - 255) * t))
    for x in range(W):
        if in_rrect(x + .5, y + .5, 0, 0, W - 1, H - 1, 40):
            px[y][x] = (rgb[0], rgb[1], rgb[2], 255)

# 远山/速度线（浅色装饰）
seg(20, 52, 46, 52, 5, (255, 255, 255), 0.35)
seg(14, 70, 40, 70, 5, (255, 255, 255), 0.25)
seg(24, 88, 42, 88, 5, (255, 255, 255), 0.18)

# 轨道
seg(74, 140, 56, 170, 7, (255, 255, 255), 0.95)
seg(118, 140, 136, 170, 7, (255, 255, 255), 0.95)
seg(66, 150, 126, 150, 5, (255, 255, 255), 0.75)
seg(60, 162, 132, 162, 5, (255, 255, 255), 0.75)

# 车头（白色）
rrect(56, 32, 136, 138, 20, (255, 255, 255))
# 车头下部阴影边
rrect(56, 124, 136, 138, 8, (214, 226, 244))
# 挡风玻璃
rrect(68, 44, 124, 84, 12, (11, 42, 102))
# 玻璃高光
seg(74, 52, 96, 52, 4, (255, 255, 255), 0.35)
# 车灯
circle(76, 112, 6.5, (255, 205, 64))
circle(116, 112, 6.5, (255, 205, 64))
# 车灯下方格栅
rrect(88, 104, 104, 116, 4, (203, 216, 236))

def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r, g, b, a = px[y][x]
            raw += bytes((r, g, b, a))
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(png)
    print("wrote", path, len(png))

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here) if os.path.basename(here) == "tools" else here
    write_png(os.path.join(root, "res", "drawable", "ic_launcher.png"))
