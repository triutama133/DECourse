"""The colleagues of the job simulator. One function builds a person; the table below says what each one looks like.

    blender -b --python art/blender/people.py -- <out folder> [names...]
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit as k  # noqa: E402

SKIN = {"a": "#f0c09a", "b": "#e0a578", "c": "#c98a5c", "d": "#a96f47"}
BLACK, BROWN, GREY = "#1d1714", "#3b241a", "#a7a9ad"

# hair: short, side, quiff, curly, bob, long, bun, pony, bald, hijab | extras: glasses, beard, moustache, suit, coat, hoodie, cap
PEOPLE = {
    "kopiku-rina": dict(skin="b", hair="hijab", hc="#0f766e", top="#e7efe9", extra=""),
    "kopiku-andi": dict(skin="b", hair="side", hc=BLACK, top="#1d4ed8", extra="glasses"),
    "kopiku-sari": dict(skin="c", hair="bob", hc=BLACK, top="#b45309", extra=""),
    "kopiku-dewi": dict(skin="a", hair="hijab", hc="#7c3aed", top="#ede4fb", extra="glasses"),
    "kopiku-bayu": dict(skin="c", hair="quiff", hc=BLACK, top="#be123c", extra="beard hoodie"),
    "kopiku-hendra": dict(skin="b", hair="side", hc=GREY, top="#334155", extra="glasses suit"),
    "paynusa-fajar": dict(skin="c", hair="short", hc=BLACK, top="#1d4ed8", extra=""),
    "paynusa-maya": dict(skin="b", hair="bun", hc=BROWN, top="#047857", extra=""),
    "paynusa-lukas": dict(skin="d", hair="side", hc=BLACK, top="#4c2a85", extra="glasses suit"),
    "paynusa-putri": dict(skin="a", hair="long", hc=BLACK, top="#b45309", extra=""),
    "paynusa-teguh": dict(skin="c", hair="short", hc=GREY, top="#7d1430", extra="moustache suit"),
    "gokirim-nadia": dict(skin="b", hair="hijab", hc="#15803d", top="#e3f1e6", extra=""),
    "gokirim-agus": dict(skin="d", hair="short", hc=BLACK, top="#1d4ed8", extra="cap moustache"),
    "gokirim-yuli": dict(skin="b", hair="bob", hc=BROWN, top="#b45309", extra="glasses"),
    "gokirim-rizky": dict(skin="c", hair="curly", hc=BLACK, top="#be123c", extra="hoodie"),
    "gokirim-made": dict(skin="d", hair="short", hc=GREY, top="#334155", extra="glasses beard"),
    "cloudpulse-indah": dict(skin="b", hair="pony", hc=BLACK, top="#0e7490", extra=""),
    "cloudpulse-dimas": dict(skin="c", hair="curly", hc=BLACK, top="#1d4ed8", extra="glasses hoodie"),
    "cloudpulse-ratna": dict(skin="a", hair="hijab", hc="#7c3aed", top="#7c3aed", extra="coat"),
    "cloudpulse-kevin": dict(skin="a", hair="quiff", hc=BLACK, top="#b45309", extra="glasses"),
    "cloudpulse-arif": dict(skin="b", hair="side", hc=GREY, top="#be123c", extra="coat beard"),
    # the panels of the interview simulator
    "pasarmaya-nadya": dict(skin="a", hair="long", hc=BROWN, top="#7c3aed", extra=""),
    "pasarmaya-dimas": dict(skin="c", hair="short", hc=BLACK, top="#0f766e", extra="beard"),
    "pasarmaya-clara": dict(skin="a", hair="bob", hc=BLACK, top="#1d4ed8", extra="glasses"),
    "kilatpay-farhan": dict(skin="b", hair="quiff", hc=BLACK, top="#1d4ed8", extra="moustache suit"),
    "kilatpay-kenji": dict(skin="a", hair="side", hc=BLACK, top="#0369a1", extra=""),
    "kilatpay-maya": dict(skin="c", hair="pony", hc=BLACK, top="#be123c", extra="glasses"),
    "nusantara-tari": dict(skin="b", hair="hijab", hc="#7c3aed", top="#ede4fb", extra=""),
    "nusantara-evan": dict(skin="d", hair="curly", hc=BLACK, top="#1d4ed8", extra=""),
    "nusantara-aris": dict(skin="c", hair="short", hc=GREY, top="#0f766e", extra="glasses moustache"),
    "hr": dict(skin="b", hair="long", hc=BROWN, top="#52525b", extra="glasses"),
    "you-1": dict(skin="b", hair="short", hc=BLACK, top="#0ea5e9", extra="hoodie"),
    "you-2": dict(skin="b", hair="hijab", hc="#e8b4a0", top="#0ea5e9", extra=""),
    "you-3": dict(skin="c", hair="long", hc=BLACK, top="#0ea5e9", extra=""),
    "you-4": dict(skin="d", hair="curly", hc=BLACK, top="#0ea5e9", extra="glasses hoodie"),
}
MOODS = ("calm", "happy", "worried")


def jaw(a, b, c):
    """A round head that gets narrower at the chin."""
    t = max(0.0, -c)
    return a * (1 - 0.10 * t * t), b * (1 - 0.04 * t) - 0.05 * t, c * (1 + 0.04 * t)


def person(name, mood="calm", loc=(0, 0, 0), scale=1.0, turn=0.0):
    """Head centre at loc, looking towards -Y."""
    p = PEOPLE[name]
    x = set(p["extra"].split())
    root = k.empty(loc, scale, (0, 0, turn))
    tilt = {"calm": (0, 0), "happy": (-0.04, 0.07), "worried": (0.07, -0.05)}[mood]
    head = k.empty(rot=(tilt[0], tilt[1], 0), parent=root)
    skin = k.mat(SKIN[p["skin"]], 0.55, sss=0.12)
    hair = k.mat(p["hc"], 0.5 if p["hair"] != "hijab" else 0.8)
    dark, white = k.mat("#17120f", 0.25), k.mat("#ffffff", 0.3)

    # head
    k.ball((0, 0, 0), (0.90, 0.86, 1.0), skin, head, seg=64, shape=jaw)
    if p["hair"] != "hijab":
        for s in (-1, 1):
            k.ball((s * 0.90, 0.05, -0.06), (0.13, 0.17, 0.23), skin, head)
    k.ball((0, -0.90, -0.14), (0.115, 0.12, 0.10), skin, head)
    ez = 0.08
    for s in (-1, 1):
        k.ball((s * 0.33, -0.775, ez), (0.092, 0.06, 0.128 if mood != "happy" else 0.105), dark, head, rot=(0, 0, s * 0.35))
        k.ball((s * 0.33 + 0.035, -0.835, ez + 0.05), 0.026, white, head)
        k.ball((s * 0.53, -0.665, -0.20), (0.15, 0.05, 0.09), k.mat("#e8806a", 0.8, alpha=0.32), head, rot=(0, 0, s * 0.7))
        inner, outer = {"calm": (0.36, 0.37), "happy": (0.40, 0.42), "worried": (0.45, 0.33)}[mood]
        brow = k.mat(p["hc"] if p["hair"] != "hijab" else BLACK, 0.7)
        k.tube([(s * 0.19, -0.80, inner), (s * 0.33, -0.79, max(inner, outer) + 0.035), (s * 0.48, -0.70, outer)], 0.036, brow, head)
    lip = k.mat("#7a2f2a", 0.5)
    if mood == "happy":
        k.ball((0, -0.77, -0.40), (0.25, 0.10, 0.17), lip, head, rot=(0.25, 0, 0),
               shape=lambda a, b, c: (a, b, min(c, 0.18 + 0.32 * a * a)))
        k.ball((0, -0.80, -0.405), (0.205, 0.095, 0.07), white, head, rot=(0.25, 0, 0),
               shape=lambda a, b, c: (a, b, min(c, 0.35 + 0.5 * a * a)))
    else:
        d = 0.055 if mood == "calm" else -0.06
        k.tube([(-0.19, -0.735, -0.42 + d), (-0.09, -0.80, -0.43 - d * 0.6), (0.09, -0.80, -0.43 - d * 0.6), (0.19, -0.735, -0.42 + d)], 0.026, lip, head)

    # hair
    h = p["hair"]
    cap = (0.945, 0.91, 1.045)
    fringe = lambda a, b, c: c > 0.50 - 0.10 * a or (b > -0.10 and c > -0.18) or (b > 0.25 and c > -0.55)
    if h in ("short", "side", "quiff", "bald", "pony", "bun", "curly"):
        k.ball((0, 0.02, 0.02), cap, hair, head, keep=fringe, thick=0.07)
    if h == "side":
        k.ball((0.26, -0.40, 0.74), (0.62, 0.42, 0.24), hair, head, rot=(0.55, 0.42, 0.12))
        k.ball((-0.44, -0.40, 0.72), (0.34, 0.36, 0.20), hair, head, rot=(0.5, -0.62, -0.1))
        k.ball((0.0, 0.05, 0.90), (0.78, 0.76, 0.26), hair, head)
    if h == "quiff":
        for a, z in ((-0.42, 0.80), (-0.16, 0.90), (0.12, 0.93), (0.40, 0.84)):
            k.ball((a, -0.44, z), (0.24, 0.40, 0.25), hair, head, rot=(0.5, a * 0.9, -0.25))
        k.ball((0.0, 0.0, 0.92), (0.76, 0.74, 0.28), hair, head)
    if h == "curly":
        for i in range(46):
            a, u = i * 2.39996, i / 46
            z = 1 - u * 1.05
            r = math.sqrt(max(0, 1 - z * z))
            X, Y = r * math.cos(a), r * math.sin(a)
            if Y < -0.35 and z < 0.62:
                continue
            k.ball((X * 0.95, Y * 0.92, z * 1.05 + 0.04), 0.215, hair, head, seg=20)
    if h in ("bob", "long"):
        low = -0.62 if h == "bob" else -0.75
        k.ball((0, 0.05, 0.0), (1.03, 0.98, 1.09), hair, head, thick=0.08,
               keep=lambda a, b, c: c > 0.52 - 0.22 * a or (b > -0.32 and c > low and abs(a) > 0.35) or (b > 0 and c > low))
        if h == "bob":
            for s in (-1, 1):
                k.ball((s * 0.80, 0.02, -0.26), (0.27, 0.60, 0.62), hair, head, rot=(0, s * -0.10, 0))
            k.ball((0, 0.46, -0.30), (0.90, 0.52, 0.62), hair, head)
        else:
            k.ball((0, 0.52, -0.75), (0.92, 0.42, 1.15), hair, head)
            for s in (-1, 1):
                k.ball((s * 0.80, 0.0, -0.85), (0.22, 0.36, 0.85), hair, head, rot=(0, s * 0.10, 0))
    if h == "bun":
        k.ball((0, 0.42, 0.98), (0.40, 0.36, 0.34), hair, head)
    if h == "pony":
        k.ball((0.0, 0.92, 0.55), (0.24, 0.26, 0.24), hair, head)
        k.ball((0.62, 0.85, -0.25), (0.28, 0.28, 0.85), hair, head, rot=(0, -0.35, 0))
    if h == "hijab":
        k.ball((0, 0.05, 0.0), (1.06, 1.0, 1.14), hair, head, thick=0.09,
               keep=lambda a, b, c: b > -0.05 or (a / 0.70) ** 2 + ((c + 0.03) / 0.74) ** 2 > 1)
        k.ball((0, 0.02, -1.12), (0.86, 0.74, 0.42), hair, root)
        k.ball((0, -0.12, -1.52), (1.18, 0.78, 0.50), hair, root)
        k.tube([(-0.72, -0.60, -1.02), (-0.2, -0.86, -1.30), (0.45, -0.88, -1.42), (0.95, -0.55, -1.34)], 0.055, hair, root)

    # face extras
    if "glasses" in x:
        f = k.mat("#22252b", 0.3)
        for s in (-1, 1):
            k.ring((s * 0.33, -0.875, 0.07), 0.235, 0.024, f, head, rot=(math.pi / 2, 0, s * 0.22), scale=(1.12, 0.98, 1))
            k.tube([(s * 0.57, -0.80, 0.09), (s * 0.80, -0.50, 0.10), (s * 0.93, 0.0, 0.08)], 0.02, f, head)
        k.tube([(-0.09, -0.92, 0.10), (0, -0.95, 0.13), (0.09, -0.92, 0.10)], 0.022, f, head)
    if "beard" in x:
        k.ball((0, -0.10, -0.40), (0.745, 0.71, 0.69), hair, head, thick=0.03,
               keep=lambda a, b, c: b < 0.45 and c < 0.18 - 0.1 * abs(a) and not (b < -0.4 and abs(a) < 0.40 and c > -0.26))
    if "moustache" in x or "beard" in x:
        for s in (-1, 1):
            k.ball((s * 0.12, -0.80, -0.285), (0.15, 0.05, 0.045), hair, head, rot=(0, s * 0.28, s * 0.2))
    if "cap" in x:
        c = k.mat(p["top"], 0.7)
        k.ball((0, 0.02, 0.10), (1.0, 0.98, 1.06), c, head, keep=lambda a, b, z: z > 0.38, thick=0.05)
        k.ball((0, -0.92, 0.50), (0.66, 0.52, 0.07), c, head, rot=(0.12, 0, 0))

    # body
    top = k.mat(p["top"], 0.75)
    k.cyl((0, 0.05, -1.15), 0.34, 0.7, skin, root)
    outer = k.mat("#f4f6f8", 0.7) if "coat" in x else top
    k.ball((0, 0.12, -2.42), (1.42, 0.80, 1.15), outer, root)
    for s in (-1, 1):
        k.ball((s * 1.18, 0.14, -2.45), (0.46, 0.50, 0.92), outer, root, rot=(0, s * -0.16, 0))
    if h != "hijab":
        if "suit" in x or "coat" in x:
            inner = k.mat("#ffffff" if "suit" in x else p["top"], 0.6)
            k.ball((0, -0.12, -1.98), (0.46, 0.60, 0.72), inner, root)
            if "suit" in x:
                k.ball((0, -0.70, -1.95), (0.085, 0.05, 0.42), k.mat("#b91c1c", 0.5), root, rot=(-0.12, 0, 0))
        elif "hoodie" in x:
            k.ring((0, 0.06, -1.36), 0.56, 0.17, top, root, rot=(-0.12, 0, 0), scale=(1, 0.86, 1))
            for s in (-1, 1):
                k.tube([(s * 0.16, -0.58, -1.55), (s * 0.18, -0.72, -1.85), (s * 0.16, -0.76, -2.15)], 0.028, white, root)
        else:
            k.ring((0, 0.02, -1.37), 0.43, 0.085, white if p["top"] not in ("#ffffff",) else top, root, rot=(-0.14, 0, 0), scale=(1, 0.9, 1))
    if "coat" in x:
        st = k.mat("#1f2937", 0.4)
        k.tube([(-0.55, -0.35, -1.55), (-0.52, -0.78, -2.0), (0.05, -0.86, -2.35), (0.52, -0.80, -2.0), (0.55, -0.35, -1.55)], 0.045, st, root)
        k.ball((0.05, -0.88, -2.42), (0.12, 0.07, 0.12), k.mat("#cbd5e1", 0.25, metal=0.8), root)
    return root


def studio():
    k.lamp((-3.2, -4.6, 3.6), (0, 0, -0.3), 420, 3.0, "#fff3e2")
    k.lamp((3.8, -3.4, 0.8), (0, 0, -0.3), 130, 4.0, "#dfeaff")
    k.lamp((1.8, 3.6, 3.2), (0, 0, 0), 330, 2.0, "#ffffff")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    for n in args[1:] or PEOPLE:
        for mood in MOODS:
            k.reset(320, 320, samples=24)
            studio()
            person(n, mood)
            k.camera((0, -9.2, -0.15), (0, 0, -0.42), lens=92)
            k.render(out / f"{n}-{mood}.png")
