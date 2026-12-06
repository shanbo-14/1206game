#!/usr/bin/env python3
"""
gen_icons.py - 產生 PWA 所需的所有 PNG 圖示（只用 Python 標準函式庫，不需安裝 Pillow）

用法:
    python3 gen_icons.py

輸出到 ./icons/ :
    icon-72/96/128/144/152/180/192/384/512.png   一般圖示
    maskable-192.png / maskable-512.png          Android 自適應(maskable)圖示
    favicon-32.png                               瀏覽器分頁圖示

圖示主題：霓虹賽道 (Synthwave 夕陽 + 透視網格賽道)
"""
import math
import os
import struct
import zlib

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")

HORIZON = 0.56      # 地平線位置 (0~1)
VP = (0.5, HORIZON)  # 消失點


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


C_SKY_TOP = hex2rgb("#02010a")
C_SKY_MID = hex2rgb("#1a0b4a")
C_SKY_HOR = hex2rgb("#ff007f")
C_GROUND = hex2rgb("#07071a")
C_CYAN = hex2rgb("#00f3ff")
C_PINK = hex2rgb("#ff0080")
C_SUN_TOP = hex2rgb("#ffea00")
C_SUN_BOT = hex2rgb("#ff0055")


def dist_point_segment(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = clamp(t)
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy)


def glow(d, core_w, spread, strength):
    """線條光暈：中心亮核 + 外圍指數衰減"""
    core = clamp(1.0 - d / core_w) if d < core_w else 0.0
    return clamp(core + strength * math.exp(-d / spread))


def shade(x, y):
    """回傳 (x, y) 在「內容座標」(0~1) 中的顏色"""
    # ---------- 天空 ----------
    if y < HORIZON:
        t = y / HORIZON
        if t < 0.55:
            col = mix(C_SKY_TOP, C_SKY_MID, t / 0.55)
        else:
            col = mix(C_SKY_MID, C_SKY_HOR, ((t - 0.55) / 0.45) ** 1.6)

        # 數位太陽（下半部有橫向切條）
        sx, sy, sr = 0.5, 0.40, 0.19
        d = math.hypot(x - sx, y - sy)
        if d < sr:
            lower = (y - (sy - sr)) / (2 * sr)  # 0 頂 → 1 底
            stripe_on = True
            if lower > 0.55:
                k = (lower - 0.55) / 0.45        # 0~1
                period = 0.11 - 0.05 * k
                frac = ((y * 1.0) % period) / period
                stripe_on = frac > (0.25 + 0.45 * k)
            if stripe_on:
                sun = mix(C_SUN_TOP, C_SUN_BOT, lower)
                edge = clamp((sr - d) / 0.006)
                col = mix(col, sun, edge)
        else:
            # 太陽外圍光暈
            col = tuple(clamp(col[i] + C_SUN_BOT[i] * 0.35 * math.exp(-(d - sr) / 0.06)) for i in range(3))
        return col

    # ---------- 地面 ----------
    depth = (y - HORIZON) / (1.0 - HORIZON)          # 0 (遠) → 1 (近)
    col = mix(mix(C_GROUND, C_SKY_HOR, 0.18), C_GROUND, clamp(depth * 3))
    half_w = 0.42 * depth                             # 此深度的路面半寬
    on_road = abs(x - 0.5) <= half_w

    r, g, b = col

    # 左 / 右 護欄（青 / 粉）
    lx, ly = 0.5 - 0.42, 1.0
    rx, ry = 0.5 + 0.42, 1.0
    dl = dist_point_segment(x, y, VP[0], VP[1], lx, ly)
    dr = dist_point_segment(x, y, VP[0], VP[1], rx, ry)
    w = 0.006 + 0.010 * depth
    gl = glow(dl, w, 0.02 + 0.02 * depth, 0.30)
    gr = glow(dr, w, 0.02 + 0.02 * depth, 0.30)
    r += C_CYAN[0] * gl + C_PINK[0] * gr
    g += C_CYAN[1] * gl + C_PINK[1] * gr
    b += C_CYAN[2] * gl + C_PINK[2] * gr

    # 橫向網格線（透視間距）
    if on_road and depth > 0.0:
        for i in range(1, 9):
            yi = HORIZON + (1.0 - HORIZON) * (i / 8.0) ** 2
            d = abs(y - yi)
            if d < 0.06:
                gh = glow(d, 0.004 + 0.004 * depth, 0.012, 0.22) * 0.8
                r += C_CYAN[0] * gh
                g += C_CYAN[1] * gh
                b += C_CYAN[2] * gh

    # 中央虛線（粉紅）
    if on_road:
        dc = abs(x - 0.5)
        wc = 0.003 + 0.010 * depth
        if dc < wc * 3:
            # 以透視決定虛線節奏
            phase = (1.0 / max(depth, 0.02)) * 0.9
            if int(phase) % 2 == 0:
                gc = glow(dc, wc, wc * 1.5, 0.3)
                r += C_PINK[0] * gc
                g += C_PINK[1] * gc
                b += C_PINK[2] * gc

    # 地平線亮帶
    dh = abs(y - HORIZON)
    gh = math.exp(-dh / 0.012) * 0.9
    r += C_SKY_HOR[0] * gh
    g += C_SKY_HOR[1] * gh * 0.6
    b += C_SKY_HOR[2] * gh

    return (clamp(r), clamp(g), clamp(b))


def render(size, maskable):
    """
    maskable=True  : 內容縮到安全區(約 70%)，其餘為滿版背景，可被系統裁成圓形/圓角
    maskable=False : 內容縮放 92%，背景以圓角方形呈現（四角透明感用深色填滿）
    """
    scale = 0.70 if maskable else 0.94
    off = (1.0 - scale) / 2.0
    rows = []
    corner = 0.0 if maskable else 0.18  # 一般圖示的圓角比例
    for py in range(size):
        row = bytearray([0])  # PNG filter type 0
        v = (py + 0.5) / size
        for px in range(size):
            u = (px + 0.5) / size
            # 內容座標：把整個畫布映射到內容區，邊緣以延伸方式填滿
            cx = clamp((u - off) / scale)
            cy = clamp((v - off) / scale)
            col = shade(cx, cy)

            if corner > 0:
                # 圓角：角落外側使用深色背景，邊緣羽化
                qx = abs(u - 0.5) - (0.5 - corner)
                qy = abs(v - 0.5) - (0.5 - corner)
                if qx > 0 and qy > 0:
                    dd = math.hypot(qx, qy) - corner
                    a = clamp(1.0 - dd * size)  # 約 1px 的抗鋸齒
                    bg = hex2rgb("#050510")
                    col = mix(bg, col, a)

            row += bytes((int(col[0] * 255 + 0.5), int(col[1] * 255 + 0.5), int(col[2] * 255 + 0.5)))
        rows.append(bytes(row))
    return b"".join(rows)


def write_png(path, size, raw):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    jobs = [(s, False, f"icon-{s}.png") for s in (72, 96, 128, 144, 152, 180, 192, 384, 512)]
    jobs += [(192, True, "maskable-192.png"), (512, True, "maskable-512.png"), (32, False, "favicon-32.png")]
    for size, mask, name in jobs:
        path = os.path.join(OUT_DIR, name)
        write_png(path, size, render(size, mask))
        print(f"✔ {name:20s} {size}x{size}{'  (maskable)' if mask else ''}")
    print(f"\n完成！圖示已輸出到: {OUT_DIR}")


if __name__ == "__main__":
    main()
