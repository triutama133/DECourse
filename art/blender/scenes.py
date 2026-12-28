"""Places for the job simulator and the moving pipeline on the front page.

    blender -b --python art/blender/scenes.py -- <out folder> <picture> [picture...]
    pictures: hq-<company>  room-<company>  desk-<0|1|2>-<ok|alert|evening|night>  pipeline-still  pipeline (all frames)
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402

import kit as k  # noqa: E402
import people  # noqa: E402

ACCENT = {"kopiku": "#9a5a24", "paynusa": "#2348b5", "gokirim": "#15803d", "cloudpulse": "#0e8aa8"}
# who sits at the table on day one: the same people as in app/js/job-career-data.js (GoKirim meets in a video call)
CAST = {"kopiku": ["sari", "rina", "andi", "dewi"], "paynusa": ["maya", "fajar", "lukas", "putri"],
        "cloudpulse": ["dimas", "indah", "kevin", "ratna"]}
M = k.mat


def tree(x, y, s=1.0):
    k.cyl((x, y, 0.25 * s), 0.05 * s, 0.5 * s, M("#7a5233"))
    for dx, dy, z, r in ((0, 0, 0.78, 0.33), (0.16, -0.08, 0.6, 0.24), (-0.16, 0.05, 0.63, 0.25)):
        k.ball((x + dx * s, y + dy * s, z * s), r * s, M("#4c9a54", 0.9))


def plate(color="#dfe7ec"):
    k.box((0, 0, -0.12), (7.4, 5.6, 0.24), M(color, 0.9), bevel=0.12)
    k.box((0, -2.15, 0.012), (7.1, 0.95, 0.03), M("#8b939c", 0.95), bevel=0.01)
    for i in range(7):
        k.box((-3 + i, -2.15, 0.035), (0.45, 0.06, 0.01), M("#f5f5f5"), bevel=0)


def wheels(parent, xs, y, r=0.16):
    for x in xs:
        for s in (-1, 1):
            k.cyl((x, s * y, r), r, 0.12, M("#22252b", 0.8), parent, rot=(math.pi / 2, 0, 0))
            k.cyl((x, s * (y + 0.05), r), r * 0.45, 0.06, M("#cbd5e1", 0.4), parent, rot=(math.pi / 2, 0, 0))


def van(x, y, color, turn=0.0, mark=None):
    e = k.empty((x, y, 0.05), 1.0, (0, 0, turn))
    k.box((-0.25, 0, 0.58), (1.25, 0.72, 0.85), M(color, 0.45), e, bevel=0.08)
    k.box((0.62, 0, 0.46), (0.55, 0.70, 0.60), M(color, 0.45), e, bevel=0.12)
    k.box((0.72, 0, 0.60), (0.40, 0.72, 0.26), M("#1e3a52", 0.15), e, bevel=0.05)
    k.box((0.91, 0, 0.32), (0.04, 0.5, 0.08), M("#fff3c4", 0.3, emit=1.0), e, bevel=0.01)
    if mark == "box":
        k.box((-0.25, -0.37, 0.62), (0.34, 0.02, 0.34), M("#f3d9a4"), e, bevel=0.01)
    if mark == "cross":
        for size in ((0.40, 0.02, 0.13), (0.13, 0.02, 0.40)):
            k.box((-0.25, -0.37, 0.64), size, M("#10a37f"), e, bevel=0)
        k.box((-0.1, 0, 1.05), (0.34, 0.2, 0.1), M("#3b82f6", 0.3, emit=1.5), e)
    wheels(e, (-0.55, 0.6), 0.34)
    return e


def windows(x0, x1, z0, z1, nx, nz, y, face="#bfe3f5", lit=0.4):
    for i in range(nx):
        for j in range(nz):
            X, Z = x0 + (i + 0.5) * (x1 - x0) / nx, z0 + (j + 0.5) * (z1 - z0) / nz
            k.box((X, y, Z), ((x1 - x0) / nx * 0.68, 0.05, (z1 - z0) / nz * 0.62), M(face, 0.15, emit=lit), bevel=0.02)


def outdoor():
    k.sun((0.75, 0.25, 0.55), 2.3)
    k.light(bpy.context.scene.world, "#dceaff", 0.55)
    k.camera((9, -12, 9.2), (0, 0.1, 1.30), ortho=10.6)


def hq_kopiku():
    plate("#e8ddcf")
    wall, trim = M("#f6ead8", 0.8), M("#7c4a1e", 0.7)
    k.box((-0.2, 0.75, 0.75), (4.2, 2.5, 1.5), wall)
    k.box((-0.2, 0.95, 2.05), (3.7, 2.1, 1.1), M("#a86a35", 0.75))
    k.box((-0.2, 0.95, 2.65), (3.9, 2.3, 0.12), trim)
    k.box((-0.2, 0.75, 1.52), (4.4, 2.7, 0.1), trim)
    windows(-1.9, 1.5, 1.68, 2.5, 5, 1, -0.11, "#ffe2a8", 0.7)
    k.box((-0.95, -0.51, 0.72), (2.2, 0.05, 0.85), M("#ffe2a8", 0.2, emit=0.7), bevel=0.02)
    k.box((1.15, -0.51, 0.62), (0.72, 0.06, 1.2), trim, bevel=0.03)
    for i in range(12):
        k.box((-2.13 + i * 0.352, -0.82, 1.32), (0.35, 0.75, 0.06), M("#ffffff" if i % 2 else "#c2410c", 0.8), rot=(0.42, 0, 0), bevel=0.01)
    k.cyl((0.45, 0.95, 3.15), 0.46, 0.85, M("#ffffff", 0.35), r2=0.62)
    k.cyl((0.45, 0.95, 3.55), 0.56, 0.06, M("#4a2a14", 0.3))
    k.ring((1.08, 0.95, 3.18), 0.25, 0.075, M("#ffffff", 0.35))
    for i, x in enumerate((0.3, 0.6)):
        k.tube([(x, 0.95, 3.7), (x + 0.12, 0.95, 3.95), (x - 0.10, 0.95, 4.15), (x + 0.03, 0.95, 4.42)], 0.05, M("#ffffff", 0.9, alpha=0.7))
    for x in (-2.0, -0.8):
        k.cyl((x, -1.28, 0.25), 0.04, 0.5, trim)
        k.cyl((x, -1.28, 0.5), 0.3, 0.05, M("#ffffff"))
        k.cyl((x + 0.05, -1.3, 0.57), 0.06, 0.09, M("#c2410c"))
        for s in (-1, 1):
            k.cyl((x + s * 0.42, -1.28, 0.15), 0.13, 0.3, M("#c2410c"))
    van(1.6, -2.1, "#c2410c", 0.0, "box")
    tree(2.8, 0.4, 1.3), tree(-3.1, 0.2, 1.2), tree(3.0, 1.7, 1.0), tree(-3.0, 1.8, 1.0)
    outdoor()


def hq_paynusa():
    plate("#dbe3f1")
    navy, glass = M("#1e3a8a", 0.5), "#a8c8ff"
    k.box((-0.7, 0.85, 1.75), (2.0, 1.9, 3.5), M("#2f55c0", 0.35))
    windows(-1.6, 0.2, 0.55, 3.35, 4, 6, -0.12, glass, 0.7)
    k.box((-0.7, 0.85, 3.56), (2.2, 2.1, 0.14), navy)
    k.box((1.3, 0.9, 1.05), (1.9, 1.7, 2.1), M("#e9eefb", 0.6))
    windows(0.45, 2.15, 0.6, 2.0, 4, 3, 0.03, glass, 0.6)
    k.box((1.3, 0.9, 2.15), (2.05, 1.85, 0.1), navy)
    k.box((-0.7, -0.16, 0.3), (0.9, 0.1, 0.6), M("#0b1f52", 0.3))
    gold = M("#f4b740", 0.3, metal=0.35)
    for i, (x, n) in enumerate(((-2.55, 4), (-2.1, 7), (-2.9, 2))):
        for j in range(n):
            k.cyl((x + 0.03 * (j % 2), -0.95 + 0.4 * (i % 2), 0.05 + j * 0.105), 0.27, 0.09, gold)
    c = k.empty((1.45, -0.95, 0.72), 1.0, (0.0, -0.18, 0.35))
    k.box((0, 0, 0), (1.5, 0.07, 0.95), M("#111c44", 0.35), c, bevel=0.03)
    k.box((-0.45, -0.045, 0.12), (0.24, 0.02, 0.18), gold, c, bevel=0.01)
    k.box((0, -0.045, -0.25), (1.2, 0.02, 0.07), M("#8fb0ff"), c, bevel=0)
    for j in range(3):   # "contactless" waves
        k.tube([(0.36 + j * 0.11, -0.05, 0.16 - j * 0.03), (0.44 + j * 0.12, -0.05, 0.27), (0.36 + j * 0.11, -0.05, 0.38 + j * 0.03)], 0.018, M("#8fb0ff"), c)
    van(-1.6, -2.1, "#ffffff", 0.0)
    tree(3.1, 0.2, 1.2), tree(-2.7, 1.5, 1.3), tree(3.0, 1.9, 1.0)
    outdoor()


def hq_gokirim():
    plate("#dfe9df")
    k.box((-0.4, 0.95, 0.95), (4.6, 2.3, 1.9), M("#eef3ee", 0.8))
    k.box((-0.4, 0.95, 1.95), (4.85, 2.55, 0.16), M("#15803d", 0.6))
    k.box((-0.4, -0.23, 1.62), (4.6, 0.06, 0.3), M("#15803d", 0.6), bevel=0.01)
    for x in (-1.85, -0.4, 1.05):
        k.box((x, -0.22, 0.65), (1.1, 0.07, 1.25), M("#94a3a0", 0.6), bevel=0.01)
        for j in range(6):
            k.box((x, -0.265, 0.16 + j * 0.2), (1.04, 0.02, 0.03), M("#6b7a77"), bevel=0)
    k.box((-0.4, -0.27, 0.42), (1.02, 0.06, 0.8), M("#26332d", 0.9), bevel=0)
    k.box((0.5, 1.2, 2.5), (1.6, 1.2, 0.95), M("#cfe3d4", 0.8))
    windows(-0.2, 1.2, 2.2, 2.8, 3, 1, 0.58, "#bfe9ff", 0.6)
    k.cyl((-1.8, 1.2, 2.5), 0.05, 1.0, M("#64748b"))
    k.ball((-1.8, 1.2, 3.0), 0.36, M("#e2e8f0", 0.4), keep=lambda a, b, c: b > 0.1, thick=0.03, rot=(0.5, 0, 0.6))
    rnd = random.Random(4)
    for x, y, z, s in ((-2.7, -1.0, 0, .5), (-2.2, -1.15, 0, .38), (-2.62, -1.0, .5, .36), (2.35, -0.85, 0, .55), (2.9, -0.75, 0, .42), (2.42, -0.85, .55, .4), (0.3, -1.05, 0, .36)):
        k.box((x, y, z + s / 2), (s, s, s), M("#d9a566", 0.85), rot=(0, 0, rnd.uniform(-.3, .3)), bevel=0.02)
        k.box((x, y, z + s / 2), (s * 0.16, s * 1.01, s * 1.01), M("#f3dcae", 0.7), rot=(0, 0, 0), bevel=0)
    van(-1.7, -2.1, "#16a34a", 0.0, "box")
    van(1.3, -2.1, "#16a34a", 0.0, "box")
    tree(3.1, 0.9, 1.2), tree(-3.25, 0.9, 1.1), tree(3.1, 2.1, 0.9)
    outdoor()


def hq_cloudpulse():
    plate("#dcebf0")
    w = M("#f7fbfc", 0.7)
    k.box((0, 1.0, 1.35), (2.2, 2.0, 2.7), w)
    for s in (-1, 1):
        k.box((s * 1.85, 1.05, 0.85), (1.6, 1.7, 1.7), M("#e4f1f5", 0.7))
        windows(s * 1.85 - 0.72, s * 1.85 + 0.72, 0.3, 1.6, 3, 2, 0.18, "#a5e3f2", 0.6)
        k.box((s * 1.85, 1.05, 1.74), (1.7, 1.8, 0.08), M("#0e7490", 0.6))
    windows(-1.0, 1.0, 0.85, 1.7, 4, 1, -0.02, "#a5e3f2", 0.6)
    k.box((0, 1.0, 2.75), (2.35, 2.15, 0.1), M("#0e7490", 0.6))
    for size in ((0.72, 0.08, 0.24), (0.24, 0.08, 0.72)):
        k.box((0, -0.04, 2.2), size, M("#10a37f", 0.4, emit=0.3), bevel=0.02)
    k.box((0, -0.35, 0.68), (1.5, 0.9, 0.1), M("#0e7490", 0.6))
    for x in (-0.65, 0.65):
        k.cyl((x, -0.7, 0.34), 0.04, 0.66, M("#94a3b8"))
    k.box((0, -0.01, 0.32), (0.9, 0.06, 0.62), M("#7fd3e6", 0.15, emit=0.4), bevel=0.01)
    for x, z, r in ((-0.62, 3.55, .38), (-0.15, 3.75, .5), (0.42, 3.68, .44), (0.82, 3.5, .3), (0.1, 3.48, .42)):
        k.ball((x, 1.0, z), r, M("#ffffff", 0.9))
    k.tube([(-0.8, 0.50, 3.52), (-0.4, 0.44, 3.52), (-0.25, 0.42, 3.85), (-0.05, 0.42, 3.25), (0.12, 0.42, 3.62), (0.3, 0.42, 3.52), (0.75, 0.48, 3.52)], 0.04, M("#e11d48", 0.4, emit=0.6))
    van(1.5, -2.1, "#ffffff", 0.0, "cross")
    tree(-3.1, 0.0, 1.2), tree(3.2, 0.0, 1.2), tree(-1.7, -0.9, 0.7), tree(1.7, -0.9, 0.7)
    outdoor()


def chart(x, y, z, w, h, alert, parent=None, seed=1, night=False):
    """A dashboard on a screen that looks towards -Y."""
    back = "#2a0f14" if alert else "#0f1a2b"
    k.box((x, y, z), (w, 0.02, h), M(back, 0.4, emit=0.5), parent, bevel=0.005)
    rnd = random.Random(seed)
    n = 7
    vals = [0.45 + 0.4 * rnd.random() for _ in range(n)]
    if alert:
        vals[-1], vals[-2] = 0.08, 0.2
    for i, v in enumerate(vals):
        bad = alert and i >= n - 2
        bw = w * 0.80 / n
        k.box((x - w * 0.40 + bw * (i + 0.5), y - 0.015, z - h * 0.38 + v * h * 0.5 / 2), (bw * 0.65, 0.01, v * h * 0.5), M("#f43f5e" if bad else "#38a5f0", 0.4, emit=0.8), parent, bevel=0)
    pts = [(x - w * 0.40 + w * 0.80 * i / 6, y - 0.02, z + h * (0.22 + 0.10 * math.sin(i * 1.3 + seed)) - (h * 0.18 * max(0, i - 4) if alert else 0)) for i in range(7)]
    k.tube(pts, h * 0.012, M("#ffb020" if alert else "#4ade80", 0.4, emit=1.0), parent)
    k.box((x - w * 0.30, y - 0.015, z + h * 0.42), (w * 0.22, 0.01, h * 0.05), M("#94a3b8", 0.4, emit=0.8), parent, bevel=0)


def monitor(x, y, z, w, h, alert, seed, turn=0.0):
    e = k.empty((x, y, z), 1, (0, 0, turn))
    k.box((0, 0.03, h * 0.5 + 0.30), (w + 0.08, 0.06, h + 0.08), M("#1f242c", 0.4), e, bevel=0.03)
    chart(0, -0.01, h * 0.5 + 0.30, w, h, alert, e, seed)
    k.box((0, 0.08, 0.17), (0.10, 0.05, 0.36), M("#3a414c", 0.4), e)
    k.box((0, 0.05, 0.015), (0.46, 0.3, 0.03), M("#3a414c", 0.4), e)


def skyline(y, night):
    rnd = random.Random(8)
    k.box((0, y + 1.6, 2.4), (16, 0.05, 7), M("#101a3a" if night else "#c5e3f6", 1.0, emit=0.55 if night else 0.45), bevel=0)
    for i in range(20):
        h = rnd.uniform(0.35, 1.45)
        x = -5.6 + i * 0.6
        k.box((x, y + 0.9 + rnd.random() * 0.4, 0.75 + h / 2), (0.48, 0.3, h), M("#1b2852" if night else "#93bcd9", 1.0, emit=0.25 if night else 0.25), bevel=0)
        if night:
            for _ in range(5):
                k.box((x + rnd.uniform(-.16, .16), y + 0.72, 0.9 + rnd.uniform(0, h * 0.8)), (0.06, 0.02, 0.07), M("#ffd98a", 0.5, emit=1.6), bevel=0)
    if night:
        k.ball((3.7, y + 1.4, 3.35), 0.24, M("#fdf3cf", 1.0, emit=1.3))


def desk(level, state):
    alert, night = state in ("alert", "night"), state in ("night", "evening")
    wall = M("#3b4560" if night else "#e9e4da", 0.95)
    # the wall around a wide window
    k.box((0, 1.6, 0.3), (12, 0.12, 1.3), wall, bevel=0)
    k.box((0, 1.6, 4.1), (12, 0.12, 1.4), wall, bevel=0)
    for x in (-4.9, 4.9):
        k.box((x, 1.6, 2), (3.0, 0.12, 5), wall, bevel=0)
    for x in (-3.4, -1.13, 1.13, 3.4):
        k.box((x, 1.56, 2.17), (0.08, 0.12, 2.5), M("#f8fafc" if not night else "#8b95ad"), bevel=0.01)
    k.box((0, 1.5, 0.95), (7, 0.28, 0.07), M("#f8fafc" if not night else "#8b95ad"), bevel=0.01)
    skyline(2.2, night)
    k.box((0, 0, 0.0), (7.4, 1.9, 0.12), M("#b98757" if level < 2 else "#8a5a36", 0.55), bevel=0.04)
    top = 0.06
    # laptop, always there
    lx = -0.0 if level == 0 else -1.75
    e = k.empty((lx, -0.12, top), 1, (0, 0, 0.0 if level == 0 else 0.28))
    k.box((0, -0.1, 0.03), (1.25, 0.8, 0.05), M("#aab2bd", 0.35, metal=0.5), e, bevel=0.02)
    k.box((0, -0.04, 0.06), (1.08, 0.42, 0.012), M("#2b3038", 0.6), e, bevel=0)
    s = k.empty((0, 0.32, 0.05), 1, (-0.22, 0, 0), e)
    k.box((0, 0, 0.42), (1.25, 0.04, 0.84), M("#aab2bd", 0.35, metal=0.5), s, bevel=0.02)
    chart(0, -0.025, 0.42, 1.14, 0.72, alert, s, 3)
    if level >= 1:
        monitor(0.05, 0.35, top, 1.75, 1.0, alert, 5)
        k.box((0.05, -0.38, top + 0.03), (1.15, 0.36, 0.05), M("#e5e7eb", 0.6), bevel=0.02)
        k.ball((0.92, -0.38, top + 0.04), (0.10, 0.15, 0.06), M("#e5e7eb", 0.5))
    if level >= 2:
        monitor(1.88, 0.30, top, 1.5, 0.95, alert, 9, -0.30)
        k.cyl((-2.95, 0.42, top + 0.04), 0.2, 0.06, M("#1f2937", 0.4))
        k.tube([(-2.95, 0.42, top), (-3.05, 0.42, top + 0.6), (-2.95, 0.38, top + 1.1), (-2.55, 0.30, top + 1.3)], 0.03, M("#1f2937", 0.4))
        k.cyl((-2.5, 0.26, top + 1.2), 0.24, 0.24, M("#f59e0b", 0.5), r2=0.10, rot=(0, 0.35, 0))
        k.ball((-2.47, 0.24, top + 1.10), 0.10, M("#fff1c2", 0.5, emit=4))
        k.lamp((-2.45, 0.2, top + 1.0), (-2.2, -0.2, 0), 14, 0.3, "#ffd28a")
        k.cyl((3.05, -0.05, top + 0.06), 0.15, 0.12, M("#3b2a1c"))
        k.ball((3.05, -0.05, top + 0.42), (0.17, 0.10, 0.24), M("#f4b740", 0.25, metal=0.5))
        k.cyl((3.05, -0.05, top + 0.18), 0.04, 0.2, M("#f4b740", 0.25, metal=0.5))
    # mug, notebook, plant, phone
    mx = 1.35 if level == 0 else -0.98 + (0.0 if level < 2 else 0.05)
    my = -0.25 if level == 0 else -0.62
    k.cyl((mx, my, top + 0.15), 0.13, 0.3, M("#ffffff", 0.3), r2=0.145)
    k.cyl((mx, my, top + 0.295), 0.12, 0.01, M("#4a2a14", 0.3))
    k.ring((mx + 0.17, my, top + 0.15), 0.08, 0.025, M("#ffffff", 0.3))
    k.box((-1.5 if level == 0 else 1.75, -0.45, top + 0.03), (0.6, 0.45, 0.05), M("#e11d48" if level == 0 else "#2563eb", 0.7), rot=(0, 0, 0.2), bevel=0.02)
    px = 2.5 if level == 0 else -2.6 if level == 1 else 2.85
    py = 0.2 if level < 2 else 0.55
    k.cyl((px, py, top + 0.17), 0.17, 0.34, M("#e8ddcf", 0.8), r2=0.22)
    for i in range(3 + 3 * level):
        a = i * 2.4
        k.ball((px + 0.16 * math.cos(a), py + 0.12 * math.sin(a), top + 0.52 + 0.06 * (i % 3)), (0.10, 0.06, 0.24), M("#3f9a55", 0.8), rot=(0.35 * math.sin(a), 0.6 * math.cos(a), a))
    if alert:
        k.box((2.05 if level == 0 else 2.45, -0.55, top + 0.03), (0.24, 0.44, 0.03), M("#111827", 0.3), rot=(0, 0, -0.3), bevel=0.02)
        k.box((2.05 if level == 0 else 2.45, -0.55, top + 0.048), (0.20, 0.38, 0.01), M("#ff4d5e", 0.4, emit=2.2), rot=(0, 0, -0.3), bevel=0)
    k.light(bpy.context.scene.world, "#26345f" if night else "#fff4e3", 0.35 if night else 0.8)
    if night:
        k.lamp((0, -0.7, 1.3), (0, 0.4, 0.4), 16, 1.6, "#ff9aa5" if alert else "#9cc9ff")
        k.lamp((-3, -3.5, 4), (0, 0, 0.5), 55, 4, "#7f9cff")
    else:
        k.lamp((-4, -4, 5), (0, 0, 0.4), 330, 4, "#fff1dc")
        k.sun((-0.75, 0.35, 0), 1.2, "#ffe6bd")
    k.camera((0, -7.6, 3.05), (0, 0.42, 0.80), lens=45)


def room(co):
    acc = ACCENT[co]
    k.box((0, 3.4, 1.6), (13, 0.1, 5.4), M("#efeae1", 0.95), bevel=0)
    k.box((0, 3.34, -0.55), (13, 0.06, 1.1), M(acc, 0.9), bevel=0)
    k.box((-3.55, 3.3, 2.05), (2.7, 0.08, 1.7), M("#ffffff", 0.3), bevel=0.04)      # whiteboard
    for i, c in enumerate(("#fde68a", "#bfdbfe", "#fbcfe8")):
        k.box((-4.35 + i * 0.55, 3.24, 2.45), (0.4, 0.02, 0.36), M(c, 0.9), bevel=0)
    for i in range(3):
        k.box((-4.3 + i * 0.75, 3.24, 1.7), (0.48, 0.02, 0.3), M(acc, 0.8), bevel=0.02)
        if i < 2:
            k.box((-3.93 + i * 0.75, 3.24, 1.7), (0.24, 0.02, 0.03), M("#334155"), bevel=0)
    k.box((3.55, 3.32, 2.05), (2.7, 0.06, 1.7), M("#cfe8f8", 0.9, emit=0.7), bevel=0)  # window
    for i in range(7):
        h = (0.5, 0.9, 0.65, 1.15, 0.75, 1.0, 0.55)[i]
        k.box((2.42 + i * 0.38, 3.27, 1.2 + h / 2), (0.32, 0.02, h), M("#9cc4de", 1.0, emit=0.35), bevel=0)
    for x in (2.2, 3.55, 4.9):
        k.box((x, 3.24, 2.05), (0.07, 0.06, 1.75), M("#ffffff"), bevel=0)
    for z in (1.2, 2.9):
        k.box((3.55, 3.24, z), (2.77, 0.06, 0.07), M("#ffffff"), bevel=0)
    for i, n in enumerate(CAST[co]):
        x = (-3.0, -1.0, 1.0, 3.0)[i]
        k.box((x, 1.95, 0.0), (1.05, 0.14, 1.5), M("#2f3640", 0.7), bevel=0.12)
        people.person(f"{co}-{n}", "happy" if i in (1, 3) else "calm", (x, 1.25, 1.22), 0.60, -x * 0.06)
    k.box((0, -0.05, -0.12), (8.6, 1.9, 0.14), M("#c79a6b", 0.5), bevel=0.06)
    for i, x in enumerate((-3.0, -1.0, 1.0, 3.0)):
        k.cyl((x + 0.55, 0.30, 0.06), 0.10, 0.2, M("#ffffff", 0.3))
        k.box((x, 0.12, -0.03), (0.55, 0.38, 0.03), M("#ffffff" if i % 2 else acc, 0.7), rot=(0, 0, 0.1 * (i - 1)), bevel=0.01)
    k.lamp((-4, -5, 5), (0, 1, 0.7), 620, 4, "#fff1dc")
    k.lamp((5, -4, 3), (0, 1, 0.7), 220, 4, "#dfeaff")
    k.lamp((0, 2.9, 4.2), (0, 1, 1), 160, 5)
    k.light(bpy.context.scene.world, "#f4f1ff", 0.55)
    k.camera((0, -10.4, 1.95), (0, 1.0, 0.98), lens=47)


# ---------------------------------------------------------------- the moving pipeline (a loop of LOOP frames)
LOOP = 72


def belt(x0, x1, y=0.0):
    k.box(((x0 + x1) / 2, y, 0.34), (x1 - x0, 0.62, 0.10), M("#3b4452", 0.7), bevel=0.03)
    for s in (-1, 1):
        k.box(((x0 + x1) / 2, y + s * 0.34, 0.37), (x1 - x0, 0.06, 0.14), M("#aeb8c4", 0.4), bevel=0.02)
    for x in (x0 + 0.25, x1 - 0.25):
        for s in (-1, 1):
            k.cyl((x, y + s * 0.26, 0.15), 0.04, 0.32, M("#8792a0", 0.4))


def pipeline():
    k.box((0, 0, -0.1), (13.6, 4.5, 0.2), M("#cfd9e4", 0.9), bevel=0.1)
    # three sources: a cafe till, a phone app, a file cabinet
    for i, (y, c) in enumerate(((1.25, "#c2410c"), (0.0, "#2563eb"), (-1.25, "#7c3aed"))):
        k.box((-5.9, y, 0.42), (0.85, 0.75, 0.84), M(c, 0.55), bevel=0.08)
        k.box((-5.46, y, 0.42), (0.03, 0.42, 0.42), M("#1f2937", 0.8), bevel=0.01)
        belt(-5.4, -3.55, y)
    k.cyl((-5.9, 1.25, 1.02), 0.2, 0.32, M("#ffffff", 0.35), r2=0.26)
    k.box((-5.9, 0.0, 1.12), (0.12, 0.36, 0.58), M("#111827", 0.3), bevel=0.04)
    k.box((-5.83, 0.0, 1.12), (0.02, 0.28, 0.46), M("#60a5fa", 0.3, emit=1), bevel=0)
    for j in range(3):
        k.box((-5.9, -1.25, 0.90 + j * 0.10), (0.62, 0.48, 0.06), M("#ffffff" if j % 2 == 0 else "#ddd6fe"), bevel=0.01)
    # collect -> clean machine
    k.box((-3.05, 0, 0.42), (1.1, 3.5, 0.84), M("#64748b", 0.5), bevel=0.10)
    k.box((-3.05, 0, 0.88), (0.9, 3.2, 0.1), M("#94a3b8", 0.4), bevel=0.03)
    belt(-2.55, -0.95)
    k.box((-0.2, 0, 0.80), (1.6, 1.5, 1.6), M("#0f766e", 0.45), bevel=0.14)
    k.box((-0.2, -0.77, 0.95), (0.95, 0.05, 0.65), M("#0b1f1d", 0.4), bevel=0.05)
    for y in (0.0,):
        for x in (-1.02, 0.62):
            k.box((x, y, 0.64), (0.06, 0.62, 0.5), M("#0b1f1d", 0.8), bevel=0.02)
    # rejected rows fall into a red box
    k.box((-0.2, -1.62, 0.22), (0.95, 0.75, 0.06), M("#ef4444", 0.6), bevel=0.02)
    for a, b, sx, sy in ((-0.2, -1.98, 0.95, 0.05), (-0.2, -1.26, 0.95, 0.05), (-0.66, -1.62, 0.05, 0.75), (0.26, -1.62, 0.05, 0.75)):
        k.box((a, b, 0.24), (sx, sy, 0.46), M("#ef4444", 0.6), bevel=0.02)
    belt(0.7, 2.3)
    # warehouse: three stacked drums
    for j in range(3):
        k.cyl((3.15, 0, 0.36 + j * 0.60), 0.88, 0.52, M(("#1d4ed8", "#2563eb", "#3b82f6")[j], 0.4), seg=64, bevel=0.06)
        k.ball((3.15 + 0.60 * math.sin(0.4), -0.60 * 1.38 * math.cos(0.4), 0.36 + j * 0.60), 0.05, M("#4ade80", 0.4, emit=3))
    belt(4.0, 4.95)
    # the dashboard
    k.box((5.75, 0.12, 0.14), (1.0, 0.5, 0.28), M("#334155", 0.5), bevel=0.05)
    k.box((5.75, 0.12, 1.18), (1.75, 0.10, 1.85), M("#1f2937", 0.4), bevel=0.05)


def moving(frame):
    """Everything that moves, for one frame. Position depends on frame/LOOP only, so the film loops without a jump."""
    t = frame / LOOP
    made = []

    def cube(x, y, z, c, s=0.26, rot=0.0):
        made.append(k.box((x, y, z), (s, s, s), M(c, 0.4), rot=(rot, 0, rot * 0.5), bevel=0.04))

    for i, (y, c) in enumerate(((1.25, "#f97316"), (0.0, "#3b82f6"), (-1.25, "#a78bfa"))):
        for j in range(3):
            u = (t + j / 3 + i * 0.11) % 1
            bad = i == 2 and j == 1
            cube(-5.45 + u * 1.95, y, 0.53, "#ef4444" if bad else c, 0.26 if not bad else 0.22, 0.0 if not bad else 0.5)
    for j in range(3):
        u = (t + j / 3) % 1
        cube(-2.6 + u * 1.65, 0, 0.53, ("#f97316", "#ef4444", "#a78bfa")[j], 0.26, 0.5 if j == 1 else 0)
    for j in range(3):
        u = (t + j / 3) % 1
        cube(0.6 + u * 1.75, 0, 0.53, "#4ade80")
    for j in range(2):
        u = (t + j / 2) % 1
        cube(3.95 + u * 1.05, 0, 0.53, "#4ade80", 0.22)
    # one bad row per loop drops into the red box
    u = (t * 1.0 + 0.1) % 1
    if u < 0.55:
        v = u / 0.55
        cube(-0.2, -0.85 - 0.77 * v, 0.95 + 0.55 * v - 1.05 * v * v, "#ef4444", 0.22, v * 5)
    for a, b in ((-0.38, 0.32), (0.0, 0.36), (-0.1, 0.40)):
        cube(-0.2 + a, -1.62 + b * 0.3, b, "#ef4444", 0.2, a * 3)
    # the wheel in the cleaning machine
    for j in range(6):
        a = math.tau * (j / 6 + t)
        made.append(k.ball((-0.2 + 0.24 * math.cos(a), -0.82, 0.95 + 0.24 * math.sin(a)), 0.055, M("#5eead4", 0.4, emit=1.5), seg=16))
    # bars on the dashboard breathe
    for j in range(5):
        h = 0.35 + 0.16 * j + 0.10 * math.sin(math.tau * t + j * 1.1)
        made.append(k.box((5.75 - 0.60 + j * 0.30, 0.05, 0.45 + h / 2), (0.2, 0.03, h), M("#38bdf8" if j < 4 else "#4ade80", 0.4, emit=1.3), bevel=0))
    return made


def pipeline_view():
    k.sun((0.7, 0.2, 0.5), 2.2)
    k.light(bpy.context.scene.world, "#e4edff", 0.6)
    k.camera((3.0, -14, 9), (0, -0.05, 0.45), ortho=14.6)


SIZES = {"hq": (960, 640, True), "room": (1200, 520, False), "desk": (1200, 480, False), "pipeline": (1200, 560, True)}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    for a in args[1:]:
        kind, *rest = a.split("-")
        w, h, clear = SIZES[kind]
        k.reset(w, h, transparent=clear, samples=32 if kind != "pipeline" else 16)
        if kind == "hq":
            globals()[f"hq_{rest[0]}"]()
        elif kind == "room":
            room(rest[0])
        elif kind == "desk":
            desk(int(rest[0]), rest[1])
        else:
            pipeline()
            pipeline_view()
            if rest == ["still"]:
                moving(10)
                k.render(out / "pipeline-still.png")
                continue
            lo, hi = (int(rest[0]), int(rest[1])) if rest else (0, LOOP)
            for f in range(lo, hi):
                made = moving(f)
                k.render(out / f"pipeline_{f:03d}.png")
                for o in made:
                    bpy.data.objects.remove(o)
            continue
        k.render(out / f"{a}.png")
