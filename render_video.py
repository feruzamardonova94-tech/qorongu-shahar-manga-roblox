#!/usr/bin/env python3
"""
QORONG'U SHAHAR — 1-qism
Manga / 3D Roblox uslubidagi animatsion video generatori.
Chiqish: 1280x720, 24 fps, H.264 + AAC MP4 (musiqa va SFX bilan).
Ishlatish: python3 render_video.py [out.mp4]
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
FPS = 24
DURATION = 48.0
SR = 44100

FONT_BLACK = "/usr/share/fonts/truetype/noto/NotoSans-Black.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/noto/NotoSans-ExtraBold.ttf"
FONT_BOLD2 = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(size, black=True):
    p = FONT_BLACK if black else (FONT_BOLD if os.path.exists(FONT_BOLD) else FONT_BOLD2)
    return ImageFont.truetype(p if os.path.exists(p) else FONT_BOLD2, size)


def rot_x(p, a):
    x, y, z = p
    c, s = math.cos(a), math.sin(a)
    return (x, y * c - z * s, y * s + z * c)


def rot_y(p, a):
    x, y, z = p
    c, s = math.cos(a), math.sin(a)
    return (x * c + z * s, y, -x * s + z * c)


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def scale(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def norm(a):
    l = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2) + 1e-9
    return (a[0] / l, a[1] / l, a[2] / l)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


LIGHT_DIR = norm((-0.5, 0.85, -0.6))


def shade(col, k):
    return tuple(max(0, min(255, int(c * k))) for c in col)


class Camera:
    def __init__(self, pos, yaw=0.0, pitch=0.0, fov=720.0, cy_off=0.56):
        self.pos = pos
        self.yaw = yaw
        self.pitch = pitch
        self.fov = fov
        self.cy_off = cy_off

    def project(self, p):
        dx, dy, dz = sub(p, self.pos)
        cy, sy = math.cos(-self.yaw), math.sin(-self.yaw)
        X, Z = dx * cy + dz * sy, -dx * sy + dz * cy
        Y = dy
        cp, sp = math.cos(-self.pitch), math.sin(-self.pitch)
        Y, Z = Y * cp - Z * sp, Y * sp + Z * cp
        if Z < 0.15:
            return None, Z
        sx = W / 2 + (X / Z) * self.fov
        sy = H * self.cy_off - (Y / Z) * self.fov
        return (sx, sy), Z


def make_box(center, size, rx=0.0, ry=0.0, pivot=None):
    w, h, d = size[0] / 2, size[1] / 2, size[2] / 2
    local = [(-w, -h, -d), (w, -h, -d), (w, h, -d), (-w, h, -d),
             (-w, -h, d), (w, -h, d), (w, h, d), (-w, h, d)]
    out = []
    for p in local:
        q = rot_x(p, rx)
        if pivot is not None:
            q = (q[0] + pivot[0], q[1] + pivot[1], q[2] + pivot[2])
        q = rot_y(q, ry)
        out.append(add(center, q))
    return out


FACES = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 4, 7, 3), (1, 5, 6, 2), (3, 2, 6, 7), (0, 1, 5, 4)]


class SceneBuilder:
    def __init__(self, cam):
        self.cam = cam
        self.items = []

    def poly3d(self, pts, color, outline=None, shade_it=True):
        n = cross(sub(pts[1], pts[0]), sub(pts[2], pts[0]))
        if shade_it:
            k = 0.55 + 0.45 * max(0.0, dot(norm(n), LIGHT_DIR))
            col = shade(color, k)
        else:
            col = color
        proj = []
        zsum = 0.0
        for p in pts:
            xy, z = self.cam.project(p)
            if xy is None:
                return
            proj.append(xy)
            zsum += z
        self.items.append((zsum / len(pts), "poly", proj, col, outline))

    def box(self, center, size, color, rx=0.0, ry=0.0, pivot=None, outline=None):
        b = make_box(center, size, rx, ry, pivot)
        for f in FACES:
            self.poly3d([b[i] for i in f], color, outline)

    def draw(self, img):
        dr = ImageDraw.Draw(img)
        self.items.sort(key=lambda t: -t[0])
        for _, kind, pts, col, outline in self.items:
            if len(pts) >= 3:
                dr.polygon(pts, fill=col, outline=outline)
        self.items = []


SKIN = (245, 200, 70)
BLUE = (45, 115, 225)
GREEN = (75, 175, 65)
RED = (225, 40, 45)
DARK = (28, 28, 38)
DARK2 = (45, 40, 60)
PURPLE = (175, 60, 255)


def draw_character(sb, pos, yaw=0.0, t=0.0, villain=False, run=0.0, attack=0.0,
                   fall=0.0, scale_c=1.0):
    body_col = DARK if villain else BLUE
    leg_col = (25, 22, 40) if villain else GREEN
    arm_col = DARK2 if villain else SKIN
    head_col = (35, 30, 50) if villain else SKIN
    outline = (15, 15, 20)

    s = scale_c
    bob = abs(math.sin(t * 10)) * 0.12 * run
    fall_ang = fall * 1.35
    base_y = pos[1] + bob - fall * 0.6
    P = (pos[0], base_y, pos[2])

    swing = math.sin(t * 10) * 0.8 * run
    r_arm = -swing - attack * 1.6
    l_arm = swing - attack * 0.4

    def local_center(lx, ly, lz):
        p = rot_x((lx, ly, lz), -fall_ang)
        p = rot_y(p, yaw)
        return add(P, scale(p, s))

    sb.box(local_center(-0.32, 0.65, 0), (0.52 * s, 1.3 * s, 0.55 * s), leg_col,
           rx=swing - fall_ang, ry=yaw, outline=outline)
    sb.box(local_center(0.32, 0.65, 0), (0.52 * s, 1.3 * s, 0.55 * s), leg_col,
           rx=-swing - fall_ang, ry=yaw, outline=outline)
    sb.box(local_center(0, 1.95, 0), (1.2 * s, 1.3 * s, 0.65 * s), body_col, ry=yaw, outline=outline)
    if not villain:
        sb.box(local_center(0, 1.35, 0), (1.24 * s, 0.14 * s, 0.69 * s), RED, ry=yaw, outline=outline)
        sb.box(local_center(0, 1.9, -0.42), (1.15 * s, 1.45 * s, 0.12 * s), RED, ry=yaw, outline=outline)
    else:
        sb.box(local_center(0, 2.05, 0.35), (0.4 * s, 0.4 * s, 0.06 * s), PURPLE, ry=yaw, outline=None)

    for side, ang in [(-1, l_arm), (1, r_arm)]:
        q_local = rot_x((0, -0.62, 0), ang)
        c = local_center(side * 0.88, 2.45, 0)
        c = add(c, scale(rot_y(q_local, yaw), s))
        sb.box(c, (0.45 * s, 1.3 * s, 0.48 * s), arm_col, rx=ang - fall_ang, ry=yaw, outline=outline)

    head_c = local_center(0, 3.25, 0)
    sb.box(head_c, (1.05 * s, 1.0 * s, 1.0 * s), head_col, ry=yaw, outline=outline)

    if not villain:
        sb.box(local_center(0, 3.52, 0), (1.1 * s, 0.18 * s, 1.05 * s), RED, ry=yaw, outline=outline)

    fy = 3.32
    fz = 0.52
    for ex in (-0.23, 0.23):
        eye_col = PURPLE if villain else (20, 20, 25)
        sb.box(local_center(ex, fy, fz), (0.15 * s, 0.2 * s, 0.05 * s), eye_col, ry=yaw)
        if villain:
            sb.box(local_center(ex, fy, fz + 0.02), (0.24 * s, 0.28 * s, 0.02 * s), (120, 30, 220), ry=yaw)
    if not villain:
        sb.box(local_center(0, 3.05, fz), (0.36 * s, 0.07 * s, 0.05 * s), (60, 35, 20), ry=yaw)


rng_global = np.random.default_rng(42)
CITY = []
for i in range(46):
    ang = (i / 46.0) * math.pi * 2
    r = 34 + rng_global.uniform(0, 16)
    bx, bz = math.cos(ang) * r, math.sin(ang) * r
    bw, bd = rng_global.uniform(5, 9), rng_global.uniform(5, 9)
    bh = rng_global.uniform(12, 38)
    col = (28 + rng_global.integers(0, 12), 32 + rng_global.integers(0, 12), 58 + rng_global.integers(0, 20))
    CITY.append((bx, bz, bw, bd, bh, col))


def sky_gradient(top_col, bot_col):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    t = np.linspace(0, 1, H)[:, None]
    for c in range(3):
        arr[:, :, c] = (top_col[c] * (1 - t) + bot_col[c] * t).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


SKY_NIGHT = sky_gradient((8, 10, 28), (42, 34, 86))
SKY_DAWN = sky_gradient((255, 135, 90), (255, 225, 150))
SKY_VOID = sky_gradient((12, 6, 24), (52, 14, 70))


def draw_environment(sb, dawn=False, arena=False, t=0.0, arena_shift=0.0):
    ground_col = (46, 48, 66) if not dawn else (95, 100, 118)
    if arena:
        ground_col = (40, 26, 62) if not dawn else ground_col
    N = 18
    step = 4.0
    for ix in range(-N, N):
        for iz in range(-N, N):
            x0, z0 = ix * step, iz * step
            c = ground_col if (ix + iz) % 2 == 0 else shade(ground_col, 0.88)
            sb.poly3d([(x0, 0, z0), (x0 + step, 0, z0), (x0 + step, 0, z0 + step), (x0, 0, z0 + step)],
                      c, outline=(25, 25, 38) if not dawn else (60, 70, 85))

    moon_col = (255, 240, 200) if not dawn else (255, 255, 255)
    mx, mz, my = (-38, 85, 58) if not dawn else (55, 110, 42)
    sb.box((mx, my, mz), (13, 13, 3), moon_col)

    if not arena:
        for bx, bz, bw, bd, bh, col in CITY:
            bcol = (115, 95, 120) if dawn else col
            sb.box((bx, bh / 2, bz), (bw, bh, bd), bcol, outline=(30, 25, 40) if dawn else (18, 18, 30))
        for lx, lz in [(-12, -8), (12, -8), (-12, 10), (12, 10)]:
            sb.box((lx, 3.5, lz), (0.3, 7, 0.3), (60, 60, 70))
            sb.box((lx, 7.2, lz), (0.9, 0.6, 0.9), (255, 220, 120))
    else:
        glow = 1.0 + 0.05 * math.sin(t * 4)
        mx0 = arena_shift
        sb.box((mx0, 10, 34), (8 * glow, 20 * glow, 8 * glow), (255, 185, 25), ry=t * 0.4, outline=(120, 70, 0))
        sb.box((mx0, 10, 34), (3.5, 11, 8.5), (255, 240, 160), ry=t * 0.4)
        for px, pz in [(-20, 18), (20, 18), (-18, -4), (18, -4)]:
            sb.box((px, 6, pz), (3, 12, 3), (60, 35, 95), outline=(25, 15, 40))
            sb.box((px, 12.5, pz), (3.6, 1.2, 3.6), PURPLE)


def draw_3d_particles(img, cam, particles, col=(255, 200, 60), size=8):
    dr = ImageDraw.Draw(img)
    for p in particles:
        xy, z = cam.project(p)
        if xy is not None:
            r = max(2, int(size * 20 / max(z, 2)))
            dr.ellipse((xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r), fill=col)


def wrap_text(text, fnt, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if fnt.getlength(test) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


SUB_CACHE = {}


def draw_subtitle(img, speaker, text, color=(225, 40, 45)):
    key = (speaker, text)
    if key not in SUB_CACHE:
        f = font(29, black=False)
        lines = wrap_text(text, f, W - 220)
        bh = 58 + len(lines) * 38
        card = Image.new("RGBA", (W - 120, bh), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle((0, 0, card.width, card.height), radius=18, fill=(12, 14, 24, 225),
                             outline=(255, 255, 255, 230), width=3)
        cd.rounded_rectangle((18, -16, 18 + font(26).getlength(speaker) + 36, 24), radius=10, fill=color)
        cd.text((36, 4), speaker, font=font(24), fill=(255, 255, 255), anchor="lm")
        y = 34
        for ln in lines:
            cd.text((card.width // 2, y), ln, font=f, fill=(255, 255, 255), anchor="mm")
            y += 38
        SUB_CACHE[key] = card
    card = SUB_CACHE[key]
    img.paste(card, (60, H - card.height - 26), card)


def burst_text(img, text, center, scale=1.0, color=(255, 45, 45), bg=(255, 240, 40)):
    f = font(int(110 * scale))
    w = f.getlength(text)
    cx, cy = center
    pts = []
    n = 18
    rng = np.random.default_rng(int(cx + cy + len(text)))
    for i in range(n * 2):
        r = (max(w * 0.65, 160 * scale) if i % 2 == 0 else max(w * 0.42, 95 * scale)) * rng.uniform(0.9, 1.12)
        a = i * math.pi / n
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r * 0.62))
    dr = ImageDraw.Draw(img)
    dr.polygon(pts, fill=bg, outline=(10, 10, 10))
    dr.line(pts + [pts[0]], fill=(10, 10, 10), width=6)
    for ox in (-4, 0, 4):
        for oy in (-4, 0, 4):
            dr.text((cx + ox, cy + oy), text, font=f, fill=(15, 15, 15), anchor="mm")
    dr.text((cx, cy), text, font=f, fill=color, anchor="mm")


def speed_lines(img, intensity=1.0, seed=0, color=(255, 255, 255)):
    dr = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed)
    cx, cy = W / 2, H * 0.48
    for i in range(int(90 * intensity)):
        a = rng.uniform(0, math.pi * 2)
        r1 = rng.uniform(320, 520)
        r2 = 1300
        w = int(rng.integers(2, 7))
        dr.line((cx + math.cos(a) * r1, cy + math.sin(a) * r1,
                 cx + math.cos(a) * r2, cy + math.sin(a) * r2), fill=color, width=w)


def manga_bars(img, ratio=0.16):
    dr = ImageDraw.Draw(img)
    bh = int(H * ratio)
    dr.rectangle((0, 0, W, bh), fill=(5, 5, 8))
    dr.rectangle((0, H - bh, W, H), fill=(5, 5, 8))


def page_turn_wipe(img, progress, prev_img):
    if progress <= 0:
        img.paste(prev_img, (0, 0))
        return
    x_edge = max(0, min(W, int(W * (1.2 - 1.4 * progress))))
    dr = ImageDraw.Draw(img)
    if x_edge < W:
        crop = prev_img.crop((x_edge, 0, W, H))
        img.paste(crop, (x_edge, 0))
    dr.polygon([(x_edge - 25, 0), (x_edge + 60, 0), (x_edge - 60, H), (x_edge - 145, H)], fill=(245, 245, 235))
    dr.line([(x_edge - 25, 0), (x_edge - 145, H)], fill=(30, 30, 30), width=5)


def impact_flash(img, t_local):
    inv = img.convert("L").point(lambda v: 255 - v).convert("RGB")
    dr = ImageDraw.Draw(inv)
    rng = np.random.default_rng(int(t_local * 1000) + 7)
    for i in range(55):
        y0 = rng.integers(0, H)
        dr.polygon([(0, y0), (W, y0 - 220), (W, y0 - 205), (0, y0 + 16)], fill=(255, 255, 255))
    return Image.blend(img, inv, 0.88)


def rain_effect(img, t, intensity=1.0):
    dr = ImageDraw.Draw(img)
    rng = np.random.default_rng(int(t * 40))
    for i in range(int(220 * intensity)):
        x = rng.integers(0, W + 100)
        y = rng.integers(0, H + 100)
        dr.line((x, y, x - 14, y + 42), fill=(170, 195, 255), width=2)


def logo_banner(img, text, y=90, scale_s=1.0, color=(255, 40, 40)):
    f = font(int(62 * scale_s))
    dr = ImageDraw.Draw(img)
    w = f.getlength(text)
    dr.polygon([(W / 2 - w / 2 - 40, y - 48), (W / 2 + w / 2 + 40, y - 48),
                (W / 2 + w / 2 + 15, y + 48), (W / 2 - w / 2 - 15, y + 48)], fill=(12, 12, 18), outline=color)
    dr.line([(W / 2 - w / 2 - 40, y - 48), (W / 2 + w / 2 + 40, y - 48)], fill=color, width=6)
    dr.text((W / 2, y), text, font=f, fill=(255, 255, 255), anchor="mm")


def render_frame(t):
    shake_x, shake_y = 0.0, 0.0
    if t < 8.0:
        p = t / 8.0
        cam_y = 26 - 17 * min(1, p * 1.5)
        cam_z = -38 + 14 * min(1, p * 1.5)
        cam = Camera((0, cam_y, cam_z), yaw=0.0, pitch=0.35 - 0.27 * min(1, p * 1.5), fov=760)
        img = SKY_NIGHT.copy()
        sb = SceneBuilder(cam)
        draw_environment(sb, dawn=False)
        glow = 3 + math.sin(t * 5) * 0.6
        sb.box((1.2, glow, 12), (2.6, 4.5 + math.sin(t * 5), 1.6), (130, 240, 255))
        draw_character(sb, (-2.6, 0, 4), yaw=0.12, t=t)
        sb.draw(img)
        pxy, _ = cam.project((1.2, glow, 12))
        if pxy:
            px, py = pxy
            dr = ImageDraw.Draw(img, "RGBA")
            for r in (70, 45, 25):
                dr.ellipse((px - r, py - r * 1.5, px + r, py + r * 1.5), outline=(130, 240, 255), width=5)

        if 0.4 < t < 3.0:
            logo_banner(img, "QORONG'U SHAHAR", y=95, scale_s=1.25)
        if 3.0 <= t < 4.1:
            burst_text(img, "PING!", (W * 0.72, H * 0.25), scale=0.85, color=(255, 60, 0), bg=(255, 255, 0))
        if 4.2 <= t < 6.2:
            manga_bars(img, 0.22)
            dr = ImageDraw.Draw(img)
            cx, cy = W // 2, H // 2 - 20
            dr.polygon([(cx - 280, cy), (cx, cy - 110), (cx + 280, cy), (cx, cy + 100)], fill=(255, 255, 255), outline=(0, 0, 0))
            dr.line([(cx - 280, cy), (cx, cy - 110), (cx + 280, cy)], fill=(0, 0, 0), width=14)
            dr.ellipse((cx - 75, cy - 85, cx + 75, cy + 80), fill=(190, 30, 40), outline=(0, 0, 0), width=8)
            dr.ellipse((cx - 32, cy - 45, cx + 32, cy + 40), fill=(15, 15, 20))
            dr.ellipse((cx - 55, cy - 50, cx - 20, cy - 15), fill=(255, 255, 255))
            dr.text((W // 2, H - 75), "«Har kecha bir o'yinchi o'g'irlanadi...»", font=font(44), fill=(255, 255, 255), anchor="mm")

        if 1.2 <= t < 4.1:
            draw_subtitle(img, "RAMON (ichkaridan)", "Yana o'sha yorug'lik... har kecha o'yinchi o'g'irlanadi.")
        elif 4.2 <= t < 7.8:
            draw_subtitle(img, "RAMON", "Kimga xabar berishim kerak? Vaqt tugamoqda!")
        return img

    elif t < 17.0:
        lt = t - 8.0
        chase = min(1.0, lt / 3.5)
        cam = Camera((math.sin(lt * 2) * 1.0, 3.4 + math.sin(lt * 14) * 0.1, -14 + chase * 2), yaw=-0.08, pitch=0.02, fov=820)
        img = SKY_NIGHT.copy()
        sb = SceneBuilder(cam)
        draw_environment(sb, dawn=False)
        run_spd = 1.0 if lt < 2.6 else 0.05
        ram_x = -3.2 + min(lt, 2.6) * 0.65
        draw_character(sb, (ram_x, 0, 0), yaw=-math.pi * 0.45, t=t, run=run_spd)
        if lt > 2.6:
            sc = min(1.15, (lt - 2.6) * 4)
            draw_character(sb, (1.9, 0, 1.2), yaw=math.pi * 0.88, t=t, villain=True, run=0.0, scale_c=sc)
        sb.draw(img)
        if lt < 3.4:
            speed_lines(img, intensity=1.0, seed=int(t * FPS))
        if 2.6 <= lt < 3.3:
            flash = Image.new("RGB", (W, H), (255, 255, 255))
            img = Image.blend(img, flash, 0.35 * (1 - (lt - 2.6) / 0.7))
        if 3.4 <= lt < 4.2:
            burst_text(img, "DON!", (W * 0.5, H * 0.28), scale=1.15, color=(230, 20, 20), bg=(255, 230, 40))
        if 1.0 <= lt < 2.8:
            draw_subtitle(img, "RAMON", "To'xtash vaqti emas!")
        elif 4.4 <= lt < 8.8:
            draw_subtitle(img, "QORA FIGURA", "Bu shaharga yangi boss keldi... Robux barcha narsani o'zgartiradi.", color=(120, 40, 200))
        return img

    elif t < 25.0:
        lt = t - 17.0
        img = SKY_VOID.copy()
        prev = SKY_NIGHT.copy()
        sbp = SceneBuilder(Camera((0, 3.4, -12), yaw=-0.08, pitch=0.02, fov=820))
        draw_environment(sbp)
        draw_character(sbp, (1.9, 0, 1.2), yaw=math.pi * 0.88, villain=True, scale_c=1.15)
        draw_character(sbp, (-1.5, 0, 0), yaw=-math.pi * 0.45)
        sbp.draw(prev)

        dr0 = ImageDraw.Draw(img)
        rng_s = np.random.default_rng(9)
        for _ in range(120):
            sx, sy = rng_s.integers(0, W), rng_s.integers(0, int(H * 0.6))
            r = int(rng_s.integers(1, 3))
            dr0.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(200, 170, 255))

        if lt > 5.4:
            half_w = W // 2
            left = SKY_NIGHT.copy()
            sb_l = SceneBuilder(Camera((0, 3.2, -7.5), fov=820))
            draw_environment(sb_l)
            draw_character(sb_l, (0, 0, 0), yaw=math.pi, t=t)
            sb_l.draw(left)
            left = left.crop((half_w // 2, 0, half_w + half_w // 2, H))

            right = SKY_VOID.copy()
            sb_r = SceneBuilder(Camera((0, 3.2, -7.5), fov=820))
            draw_environment(sb_r, arena=True, t=t, arena_shift=-18)
            draw_character(sb_r, (0, 0, 0), yaw=math.pi, t=t, villain=True)
            sb_r.draw(right)
            right = right.crop((half_w // 2, 0, half_w + half_w // 2, H))

            canvas = Image.new("RGB", (W, H))
            canvas.paste(left, (0, 0))
            canvas.paste(right, (half_w, 0))
            dr = ImageDraw.Draw(canvas)
            dr.line([(half_w, 0), (half_w, H)], fill=(255, 255, 255), width=22)
            dr.line([(half_w - 9, 0), (half_w - 9, H)], fill=(10, 10, 10), width=4)
            dr.line([(half_w + 9, 0), (half_w + 9, H)], fill=(10, 10, 10), width=4)
            burst_text(canvas, "VS", (half_w, H // 2 - 30), scale=1.3, color=(255, 30, 30), bg=(255, 255, 255))
            img = canvas
        else:
            cam = Camera((0, 3.4, -11.5), yaw=0.0, pitch=0.04, fov=780)
            sb = SceneBuilder(cam)
            draw_environment(sb, arena=True, t=t)
            draw_character(sb, (2.1, 0, 0.5), yaw=-math.pi * 0.88, t=t, villain=True)
            draw_character(sb, (-2.5, 0, 0), yaw=math.pi * 0.85, t=t)
            sb.draw(img)
            mask_off = lt > 3.2
            if not mask_off and lt > 0.5:
                dr = ImageDraw.Draw(img)
                dr.rounded_rectangle((W * 0.64, 205, W * 0.64 + 150, 205 + 52), 12, fill=(90, 30, 150), outline=(255, 255, 255), width=4)
                dr.text((W * 0.64 + 75, 231), "NIQOB", font=font(28), fill=(255, 255, 255), anchor="mm")
            if 3.0 <= lt < 3.6:
                img = impact_flash(img, lt)
                burst_text(img, "BUM!", (W * 0.5, H * 0.3), scale=1.0, color=(160, 0, 255), bg=(255, 255, 0))

        if lt < 1.0:
            page_turn_wipe(img, lt / 1.0, prev)
        if 1.3 <= lt < 3.0:
            draw_subtitle(img, "RAMON", "Sen kim san?!")
        elif 3.6 <= lt < 5.4:
            draw_subtitle(img, "QORA FIGURA", "Qara-chi... men sening qorong'u nusxangman!", color=(120, 40, 200))
        elif lt >= 5.4:
            draw_subtitle(img, "QORA RAMON", "Men — sening o'yin ichidagi ko'tarilgan versiyangman.", color=(120, 40, 200))
        return img

    elif t < 39.0:
        lt = t - 25.0
        hit1, hit3 = 2.2, 7.0
        slowmo = 4.6 <= lt < 6.8
        cam_shake = 0.0
        if abs(lt - hit1) < 0.3:
            cam_shake = 0.35 * (1 - abs(lt - hit1) / 0.3)
        if abs(lt - hit3) < 0.5:
            cam_shake = 0.6 * (1 - abs(lt - hit3) / 0.5)
        import random as _r
        rr = _r.Random(int(t * 1000))
        shake_x, shake_y = rr.uniform(-cam_shake, cam_shake) * 80, rr.uniform(-cam_shake, cam_shake) * 60

        ang = 0.0 if lt < 2.0 else (0.6 * min(1, (lt - 2.0) / 0.5) if lt < 4.4 else -0.3)
        cam = Camera((math.sin(ang) * 16, 4.8 if not slowmo else 3.0, -math.cos(ang) * 16),
                     yaw=-ang, pitch=0.16, fov=800, cy_off=0.52)
        img = SKY_VOID.copy()
        sb = SceneBuilder(cam)
        draw_environment(sb, arena=True, t=t)

        ram_pos = (-3.2, 0, 1.5)
        r_attack = 0.0
        if hit1 - 0.25 < lt < hit1 + 0.35:
            prog = (lt - (hit1 - 0.25)) / 0.6
            ram_pos = (-3.2 + prog * 3.6, 0, 1.5 - prog * 1.5)
            r_attack = math.sin(prog * math.pi)
        elif hit3 - 0.3 < lt < hit3 + 0.6:
            prog = (lt - (hit3 - 0.3)) / 0.9
            ram_pos = (-3.2 + math.sin(min(1, prog) * math.pi) * 4.4, math.sin(min(1, prog) * math.pi) * 1.6, 1.5 - math.sin(min(1, prog) * math.pi) * 1.5)
            r_attack = 1.0

        v_fall = min(1.0, (lt - hit3 - 0.35) / 0.8) if lt > hit3 + 0.35 else 0.0
        v_recoil = 0.5 if (hit1 < lt < hit1 + 0.4 or hit3 < lt < hit3 + 0.6) else 0.0

        draw_character(sb, ram_pos, yaw=math.pi * 0.36, t=t, run=0.3 if lt < 7 else 0.0, attack=r_attack)
        draw_character(sb, (2.4 + v_recoil * 2 + v_fall * 3, v_fall * 0.3, 0.0), yaw=-math.pi * 0.5, t=t,
                       villain=True, attack=0.4 if 0.3 < lt < 1.6 else 0.0, fall=v_fall)
        sb.draw(img)
        if shake_x or shake_y:
            img = img.transform((W, H), Image.AFFINE, (1, 0, shake_x, 0, 1, shake_y), fillcolor=(10, 5, 20))

        if abs(lt - hit1) < 0.12:
            img = impact_flash(img, lt)
            burst_text(img, "POW!", (W * 0.52, H * 0.36), scale=1.3, color=(255, 30, 30), bg=(255, 240, 30))
        if slowmo:
            rain_effect(img, t, intensity=1.3)
            draw_3d_particles(img, cam, [(math.sin(i * 3.1 + t) * 8, 3 + math.cos(i * 1.7 + t * 2) * 2, math.cos(i * 2.3) * 6)
                                         for i in range(30)], col=(190, 90, 255), size=10)
            burst_text(img, "SLOW-MO", (W * 0.5, 85), scale=0.65, color=(255, 255, 255), bg=(40, 40, 70))
        if abs(lt - hit3) < 0.2:
            flash = Image.new("RGB", (W, H), (255, 250, 210))
            img = Image.blend(img, flash, 0.85)
        elif hit3 <= lt < hit3 + 1.2:
            pr = (lt - hit3) / 1.2
            burst_text(img, "BOOOOM!", (W * 0.5, H * 0.33), scale=1.4 - 0.3 * pr, color=(255, 60, 0), bg=(255, 230, 30))
            dr = ImageDraw.Draw(img)
            for k in range(5):
                r = 80 + pr * 600 + k * 40
                dr.arc((W / 2 - r, H / 2 - r, W / 2 + r, H / 2 + r), 0, 360, fill=(255, 160 - k * 25, 0), width=12)

        if hit3 + 0.35 < lt < 12.5:
            parts = []
            for i in range(26):
                a = i * 2.4 + t * 2
                r = 3.0 + ((t * 3 + i) % 9)
                parts.append((5.8 + math.cos(a) * r * 0.45, 0.5 + ((t * 4 + i * 0.7) % 8), math.sin(a) * r * 0.45))
            draw_3d_particles(img, cam, parts, col=(200, 70, 255), size=6)

        if 0.3 <= lt < 2.0:
            draw_subtitle(img, "QORA RAMON", "O'yinni tugatish uchun bir urinish kifoya.", color=(120, 40, 200))
        elif hit1 + 0.15 <= lt < 4.5:
            draw_subtitle(img, "RAMON", "Bu mening serverim!")
        elif lt >= 8.2 and lt < 12.8:
            draw_subtitle(img, "QORA RAMON", "Bu... tugamaydi...", color=(120, 40, 200))
        return img

    else:
        lt = t - 39.0
        cam = Camera((0, 3.4 - min(lt, 2) * 0.2, -11.5 + lt * 0.22), yaw=0.0, pitch=0.03, fov=800)
        img = SKY_DAWN.copy()
        dr = ImageDraw.Draw(img)
        dr.ellipse((W / 2 - 120, 95 - 120, W / 2 + 120, 95 + 120), fill=(255, 250, 205))
        sb = SceneBuilder(cam)
        draw_environment(sb, dawn=True)
        draw_character(sb, (0, 0, 0), yaw=math.pi, t=t)
        sb.draw(img)

        if lt > 5.8:
            card = Image.new("RGBA", (W, H), (10, 10, 18, 215))
            img.paste(card, (0, 0), card)
            burst_text(img, "2-QISM", (W // 2, H // 2 - 65), scale=1.5, color=(255, 40, 40), bg=(255, 225, 40))
            dr = ImageDraw.Draw(img)
            dr.text((W // 2, H // 2 + 95), "TEZ KUNLARDA!", font=font(64), fill=(255, 255, 255), anchor="mm")
            dr.text((W // 2, H - 70), "QORONG'U SHAHAR  •  O'zbekcha manga-Roblox serial", font=font(28, black=False), fill=(200, 200, 220), anchor="mm")
        elif 0.5 <= lt < 5.8:
            draw_subtitle(img, "RAMON", "Agar siz ham sirli sarguzasht izlasangiz... keyingi qismga like bosing!")
            if 5.2 <= lt < 5.8:
                burst_text(img, "OOF!", (W * 0.78, 140), scale=0.8, color=(255, 255, 255), bg=(225, 40, 45))
        return img


def make_audio(path):
    n = int(DURATION * SR)
    audio = np.zeros(n, dtype=np.float32)

    pad_freqs = [(55, 82.41, 110), (49, 73.42, 98), (55, 110, 164.81)]
    for i, freqs in enumerate(pad_freqs):
        s0, s1 = int(i * 16 * SR), min(n, int((i + 1) * 16 * SR + 4 * SR))
        tt = np.arange(s1 - s0) / SR
        env = np.minimum(1, tt / 2.0) * np.minimum(1, (s1 - s0 - np.arange(s1 - s0)) / (3.0 * SR))
        sig = sum(np.sin(2 * np.pi * f * tt) * 0.5 + np.sin(2 * np.pi * f * 2.003 * tt) * 0.25 for f in freqs)
        audio[s0:s1] += sig * env * 0.045

    s0 = int(39 * SR)
    tt = np.arange(n - s0) / SR
    env = np.minimum(1, tt / 1.5) * np.minimum(1, (DURATION - 39 - tt) / 1.2)
    for f in (130.81, 164.81, 196.0, 261.63, 329.63):
        audio[s0:] += np.sin(2 * np.pi * f * tt) * 0.03 * env

    beat = 60.0 / 128
    bt = 8.0
    while bt < 38.0:
        i0 = int(bt * SR)
        L = int(0.24 * SR)
        tt = np.arange(L) / SR
        kick = np.sin(2 * np.pi * (50 + 110 * np.exp(-tt * 35)) * tt) * np.exp(-tt * 18)
        end = min(n, i0 + L)
        audio[i0:end] += kick[:end - i0] * 0.38
        ih = int((bt + beat / 2) * SR)
        nh = np.random.default_rng(ih).normal(0, 1, int(0.05 * SR)) * np.exp(-np.arange(int(0.05 * SR)) / (0.012 * SR))
        endh = min(n, ih + len(nh))
        audio[ih:endh] += nh[:endh - ih] * 0.05
        bt += beat

    def add_sfx(time_s, sig):
        i0 = int(time_s * SR)
        end = min(n, i0 + len(sig))
        audio[i0:end] += sig[:end - i0]

    L = int(1.5 * SR)
    tt = np.arange(L) / SR
    chime = (np.sin(2 * np.pi * 1568 * tt) + 0.6 * np.sin(2 * np.pi * 2349 * tt) + 0.4 * np.sin(2 * np.pi * 3136 * tt)) * np.exp(-tt * 3)
    add_sfx(3.2, chime * 0.22)
    add_sfx(4.0, chime * 0.18)

    def whoosh(dur=0.6, amp=0.25):
        L = int(dur * SR)
        noise = np.random.default_rng(L).normal(0, 1, L)
        sm = np.convolve(noise, np.ones(18) / 18, mode="same")
        env = np.sin(np.linspace(0, math.pi, L)) ** 2
        return sm * env * amp * 3

    add_sfx(8.0, whoosh(0.7, 0.3))
    add_sfx(10.6, whoosh(0.5, 0.35))
    add_sfx(17.0, whoosh(0.9, 0.3))

    def boom(amp=0.65, dur=1.1):
        L = int(dur * SR)
        tt = np.arange(L) / SR
        sub_b = np.sin(2 * np.pi * (40 + 70 * np.exp(-tt * 20)) * tt) * np.exp(-tt * 5)
        ns = np.random.default_rng(int(dur * 100)).normal(0, 1, L)
        sm = np.convolve(ns, np.ones(8) / 8, mode="same") * np.exp(-tt * 7)
        return (sub_b + sm * 1.4) * amp

    add_sfx(11.4, boom(0.5, 0.8))
    add_sfx(20.0, boom(0.5, 0.9))
    add_sfx(27.2, boom(0.8, 1.0))
    add_sfx(29.6, whoosh(0.8, 0.25))
    add_sfx(32.0, boom(0.95, 2.2))
    add_sfx(35.3, chime * 0.3)

    L = int(0.42 * SR)
    tt = np.arange(L) / SR
    f0 = 240 * np.exp(-tt * 3.5) + 75
    phase = np.cumsum(2 * np.pi * f0 / SR)
    saw = np.zeros(L)
    for h in range(1, 14):
        saw += np.sin(h * phase) / h
    env = np.minimum(1, tt / 0.015) * np.exp(-tt * 6)
    add_sfx(45.2, saw * env * 0.35)

    peak = np.max(np.abs(audio)) + 1e-6
    audio = np.tanh(audio * (1.6 / max(peak, 0.8))) * 0.9
    stereo = np.stack([audio, audio], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def render_video(out_path):
    tmp_wav = out_path.replace(".mp4", "_audio.wav")
    print("Audio sintez qilinmoqda...", flush=True)
    make_audio(tmp_wav)

    total_frames = int(DURATION * FPS)
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", tmp_wav,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        "-shortest", "-movflags", "+faststart",
        out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for i in range(total_frames):
        frame = render_frame(i / FPS)
        proc.stdin.write(np.asarray(frame, dtype=np.uint8).tobytes())
        if i % 120 == 0:
            print(f"Kadr {i}/{total_frames}", flush=True)
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="ignore")
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError("ffmpeg xatolik: " + err[-2000:])
    os.remove(tmp_wav)
    print("Tayyor:", out_path, flush=True)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "qorongu-shahar-1-qism.mp4"
    render_video(out)
