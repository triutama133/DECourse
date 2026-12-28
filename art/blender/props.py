"""Small objects for the lesson animations (app/js/lesson-scenes.js).

    blender -b --python art/blender/props.py -- <out folder> <object> [object...]
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402

import kit as k  # noqa: E402

M = k.mat


def robot(down=False):
    """The worker: the program that carries the data. When it crashes it lies on the floor with its lights off."""
    e = k.empty((0, 0, 0)) if not down else k.empty((-0.75, 0, 0.42), 1.0, (0.25, math.pi / 2, 0))
    body, dark = M("#f4f6f9" if not down else "#c3c9d2", 0.35), M("#1f2937", 0.3)
    glow = M("#4ade80", 0.3, emit=2.2) if not down else M("#ef4444", 0.4, emit=0.8)
    k.box((0, 0, 0.62), (0.86, 0.62, 0.78), body, e, bevel=0.2)
    k.box((0, 0, 1.36), (1.06, 0.74, 0.72), body, e, bevel=0.26)
    k.box((0, -0.34, 1.37), (0.82, 0.12, 0.46), dark, e, bevel=0.16)
    if down:
        for x in (-0.2, 0.2):
            for a in (0.78, -0.78):
                k.box((x, -0.42, 1.37), (0.2, 0.03, 0.05), glow, e, (0, a, 0), 0.01)
    else:
        for x in (-0.2, 0.2):
            k.ball((x, -0.40, 1.39), (0.085, 0.04, 0.115), glow, e)
    k.cyl((0, 0, 1.82), 0.025, 0.24, dark, e)
    k.ball((0, 0, 1.97), 0.085, M("#3b82f6", 0.3, emit=0.8) if not down else M("#6b7280"), e)
    for x in (-1, 1):
        k.ball((x * 0.52, 0, 0.78), 0.14, dark, e)
        k.box((x * 0.60, -0.16, 0.55), (0.2, 0.26, 0.46), M("#3b82f6", 0.4) if not down else M("#7b8696"), e, (0.4, 0, 0), 0.09)
        k.box((x * 0.24, -0.04, 0.14), (0.3, 0.46, 0.26), dark, e, bevel=0.1)
    k.box((0, -0.32, 0.66), (0.34, 0.05, 0.2), M("#3b82f6", 0.4, emit=0.4) if not down else M("#7b8696"), e, bevel=0.03)


def robot_down():
    robot(True)


def db(color="#3b82f6"):
    for i in range(3):
        z = 0.32 + i * 0.58
        k.cyl((0, 0, z), 0.86, 0.5, M(color, 0.4), bevel=0.09)
        k.cyl((0, 0, z + 0.29), 0.78, 0.1, M("#dbeafe", 0.5), bevel=0.01)
        k.ball((0.42, -0.76, z), 0.06, M("#bbf7d0", 0.3, emit=2))
    k.cyl((0, 0, 1.76), 0.86, 0.08, M(color, 0.4), bevel=0.03)


def server():
    k.box((0, 0, 1.0), (1.3, 1.0, 2.0), M("#334155", 0.4), bevel=0.1)
    for i in range(4):
        z = 0.36 + i * 0.43
        k.box((0, -0.5, z), (1.1, 0.06, 0.32), M("#0f172a", 0.35), bevel=0.03)
        for j in range(3):
            k.ball((-0.4 + j * 0.14, -0.55, z), 0.04, M(("#4ade80", "#38bdf8", "#fbbf24")[j], 0.3, emit=2))
        k.box((0.24, -0.54, z), (0.42, 0.02, 0.05), M("#64748b"), bevel=0)


def bucket():
    k.cyl((0, 0, 0.78), 0.62, 1.4, M("#16a34a", 0.4), r2=0.88, bevel=0.05)
    k.cyl((0, 0, 1.47), 0.80, 0.06, M("#064e3b", 0.8), bevel=0.01)
    k.ring((0, 0, 1.48), 0.88, 0.06, M("#4ade80", 0.35), rot=(0, 0, 0))
    k.ring((0, -0.05, 1.42), 0.86, 0.035, M("#e2e8f0", 0.3), rot=(math.pi / 2 + 0.5, 0, 0), scale=(1, 0.9, 1))


def signpost():
    """The catalog: a sign that says which version is the current one."""
    k.cyl((0, 0, 0.06), 0.6, 0.12, M("#94a3b8", 0.8), bevel=0.04)
    k.cyl((0, 0, 1.05), 0.07, 2.0, M("#8b5e34", 0.7))
    k.box((0.1, -0.09, 1.62), (1.25, 0.12, 0.44), M("#f59e0b", 0.45), bevel=0.05)
    k.box((0.72, -0.09, 1.62), (0.32, 0.119, 0.32), M("#f59e0b", 0.45), rot=(0, math.pi / 4, 0), bevel=0.03)
    k.box((0, -0.16, 1.68), (0.7, 0.02, 0.06), M("#fff7ed"), bevel=0)
    k.box((-0.08, -0.16, 1.56), (0.52, 0.02, 0.06), M("#fff7ed"), bevel=0)
    k.ball((0, 0, 2.08), 0.11, M("#8b5e34", 0.7))


def tollgate():
    """The NAT gateway: every GB that goes through pays."""
    k.box((-0.55, 0, 0.75), (0.7, 0.7, 1.5), M("#f8fafc", 0.5), bevel=0.06)
    k.box((-0.55, -0.34, 0.95), (0.46, 0.05, 0.5), M("#7dd3fc", 0.2, emit=0.3), bevel=0.02)
    k.box((-0.55, 0, 1.58), (0.92, 0.92, 0.18), M("#dc2626", 0.45), bevel=0.05)
    k.box((-0.05, -0.12, 0.45), (0.2, 0.2, 0.9), M("#475569", 0.5), bevel=0.04)
    for i in range(6):
        k.box((0.12 + i * 0.22, -0.12, 0.82 + 0.0 * i), (0.22, 0.09, 0.13), M("#dc2626" if i % 2 == 0 else "#f8fafc", 0.45), bevel=0.01)
    k.cyl((0.75, -0.3, 1.45), 0.3, 0.07, M("#facc15", 0.3, metal=0.2), rot=(math.pi / 2, 0, 0.15), bevel=0.02)
    k.cyl((0.75, -0.35, 1.45), 0.2, 0.03, M("#eab308", 0.4), rot=(math.pi / 2, 0, 0.15), bevel=0.01)


def warehouse(awake=True):
    """A cloud warehouse: lights on = you pay, lights off = it sleeps."""
    wall = M("#e2e8f0" if awake else "#64748b", 0.6)
    k.box((0, 0, 0.7), (2.0, 1.4, 1.4), wall, bevel=0.05)
    for s in (-1, 1):
        k.box((s * 0.52, 0, 1.6), (1.2, 1.6, 0.12), M("#2563eb" if awake else "#334155", 0.5), rot=(0, s * 0.32, 0), bevel=0.03)
    k.box((0, 0, 1.45), (0.9, 1.38, 0.36), wall, bevel=0.02)
    lit = M("#fde68a", 0.4, emit=1.6) if awake else M("#1e293b", 0.5)
    k.box((0, -0.7, 0.48), (0.9, 0.05, 0.9), lit, bevel=0.02)
    for i in range(3):
        k.box((0, -0.73, 0.28 + i * 0.24), (0.9, 0.02, 0.025), M("#94a3b8" if awake else "#475569"), bevel=0)
    for x in (-0.74, 0.74):
        k.box((x, -0.7, 0.85), (0.28, 0.05, 0.28), lit, bevel=0.02)


def warehouse_asleep():
    warehouse(False)


def laptop():
    k.box((0, 0, 0.07), (1.9, 1.25, 0.12), M("#cbd5e1", 0.35), bevel=0.05)
    k.box((0, -0.02, 0.135), (1.6, 0.6, 0.02), M("#475569", 0.6), bevel=0.01)
    e = k.empty((0, 0.6, 0.12), 1.0, (-0.22, 0, 0))
    k.box((0, 0, 0.62), (1.9, 0.08, 1.24), M("#cbd5e1", 0.35), e, bevel=0.04)
    k.box((0, -0.045, 0.63), (1.72, 0.02, 1.04), M("#0f172a", 0.3), e, bevel=0.01)
    for i, h in enumerate((0.3, 0.5, 0.4, 0.7)):
        k.box((-0.54 + i * 0.36, -0.065, 0.24 + h / 2), (0.22, 0.02, h), M("#38bdf8" if i < 3 else "#4ade80", 0.4, emit=1.2), e, bevel=0)


ALL = {"robot": robot, "robot-down": robot_down, "db": db, "server": server, "bucket": bucket, "signpost": signpost,
       "tollgate": tollgate, "warehouse": warehouse, "warehouse-asleep": warehouse_asleep, "laptop": laptop}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    for a in args[1:] or ALL:
        k.reset(360, 360, transparent=True, samples=32)
        ALL[a]()
        k.lamp((-3, -4, 5), (0, 0, 0.9), 260, 3)
        k.lamp((4, -2, 3), (0, 0, 0.9), 90, 3, "#dbeafe")
        k.lamp((0, 4, 4), (0, 0, 1), 160, 2)
        k.camera((3.0, -7.5, 3.9), (0, 0, 0.95), ortho=2.75)
        k.render(out / f"{a}.png")
