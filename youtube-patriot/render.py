"""Build the timeline, draw every frame, mix audio and encode the YouTube video.

usage: python3 render.py preview <seconds...>   -> PNG stills in preview/
       python3 render.py video [workers]         -> out/patriot_vs_nationalist_youtube.mp4
"""
import json, math, os, re, subprocess, sys, wave
import numpy as np
import cairo
from engine import *

ROOT = os.path.dirname(os.path.abspath(__file__))
FPS = 30
lines = json.load(open(f"{ROOT}/lines.json"))
SR = 44100


# ------------------------------------------------------------------ audio clips + envelopes
def read_wav(p):
    w = wave.open(p)
    return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


MAX_PAUSE = 0.35   # longest silence kept inside a spoken line (eleven_v3 leaves long gaps)


def tighten(a, max_pause=MAX_PAUSE, thr_db=-38):
    """Shorten every internal silence longer than max_pause, with short fades at the joins."""
    hop = SR // 100
    n = len(a) // hop
    db = 20 * np.log10(np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
    quiet = db < thr_db
    keep, i, out = int(max_pause * SR), 0, []
    s = None
    runs = []
    for k, q in enumerate(list(quiet) + [False]):
        if q and s is None: s = k
        elif not q and s is not None:
            runs.append((s * hop, k * hop)); s = None
    pos = 0
    fade = int(SR * 0.01)
    end = len(a)
    for s0, e0 in runs:
        if s0 == 0:                       # leading silence -> keep 50 ms
            pos = max(0, e0 - int(SR * 0.05)); continue
        if e0 >= (len(a) // hop) * hop:   # trailing silence -> keep 100 ms
            end = min(len(a), s0 + int(SR * 0.10)); continue
        if (e0 - s0) <= keep:
            continue
        half = keep // 2
        out.append(a[pos: s0 + half].copy())
        pos = e0 - half
    out.append(a[pos:end].copy())
    for seg in out[1:]:
        seg[:fade] *= np.linspace(0, 1, min(fade, len(seg)))
    for seg in out[:-1]:
        seg[-fade:] *= np.linspace(1, 0, min(fade, len(seg)))
    return np.concatenate(out)


clips = {l["id"]: tighten(read_wav(f"{ROOT}/clips/{l['id']}.wav")) for l in lines}


def pauses(a, thr_db=-38, min_len=0.2):
    """Internal pauses (start, end) in seconds."""
    hop = SR // 100
    n = len(a) // hop
    db = 20 * np.log10(np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
    out, s = [], None
    for k, q in enumerate(list(db < thr_db) + [False]):
        if q and s is None: s = k
        elif not q and s is not None:
            if (k - s) * 0.01 >= min_len and s > 5 and k < n - 5: out.append((s * 0.01, k * 0.01))
            s = None
    return out


def envelope(a):
    hop = SR // FPS
    n = len(a) // hop + 1
    a = np.pad(a, (0, n * hop - len(a)))
    e = np.sqrt((a.reshape(n, hop) ** 2).mean(1))
    e = e / (np.percentile(e, 95) + 1e-6)
    return np.clip(e, 0, 1)


envs = {k: envelope(v) for k, v in clips.items()}

# ------------------------------------------------------------------ timeline
GAP = 0.12
SEC_LEAD = 0.45         # time between section start and its first line
ROUND_TAIL = 0.8        # hold after a round for the score pop
sections, order = {}, []
t = 0.3
prev = None
for l in lines:
    if l["sec"] != prev:
        if prev is not None:
            t += 0.2 + (ROUND_TAIL if prev.startswith("ROUND") else 0.1)
        sections[l["sec"]] = {"start": t, "lines": []}
        order.append(l["sec"])
        t += SEC_LEAD
        prev = l["sec"]
    sec = sections[l["sec"]]
    if l["id"] == 72:   # Nash's "Ginagawa!" at the same time as Pat's
        st = sec["lines"][-1]["start"]
    else:
        st = t
    d = len(clips[l["id"]]) / SR
    sec["lines"].append(dict(id=l["id"], spk=l["spk"], text=l["text"], start=st, dur=d))
    t = max(t, st + d + GAP)
END_HOLD = 6.0
TOTAL = t + END_HOLD
for i, name in enumerate(order):
    sections[name]["end"] = sections[order[i + 1]]["start"] if i + 1 < len(order) else TOTAL
ALL = [x for n in order for x in sections[n]["lines"]]

# quiz answers appear right after the narrator's pause, just before the answer is spoken
_qname = [o for o in order if o.startswith("QUICK QUIZ")][0]
QUIZ_ANS = []
for _k in range(1, 6):
    _x = sections[_qname]["lines"][_k]
    _ps = pauses(clips[_x["id"]])
    QUIZ_ANS.append(_x["start"] + (_ps[-1][1] if _ps else _x["dur"] * 0.6))


class Sec:
    """Helper giving section-relative timing for scene code."""

    def __init__(self, name, T):
        self.name = name; s = sections[name]; self.s = s
        self.t = T - s["start"]; self.T = T
        self.ls = s["lines"]

    def L(self, k):  # start of k-th line (relative)
        return self.ls[k]["start"] - self.s["start"]

    def E(self, k):
        return self.L(k) + self.ls[k]["dur"]

    def on(self, k):
        return self.L(k) <= self.t < self.E(k)

    def at(self, k, frac=0.0):  # time at fraction of line k
        return self.L(k) + self.ls[k]["dur"] * frac

    def last_pause_end(self, k, default=0.6):
        """Relative time when the last internal pause of line k ends (e.g. before a quiz answer)."""
        ps = pauses(clips[self.ls[k]["id"]])
        if not ps: return self.at(k, default)
        return self.L(k) + ps[-1][1]

    def since(self, k):
        return self.t - self.L(k)

    @property
    def length(self):
        return self.s["end"] - self.s["start"]


def talk(spk, T):
    for x in ALL:
        if x["spk"] == spk and x["start"] <= T < x["start"] + x["dur"]:
            e = envs[x["id"]]; i = int((T - x["start"]) * FPS)
            return float(e[min(i, len(e) - 1)])
    return 0.0


# ------------------------------------------------------------------ score
ROUND_WINNER = {1: "P", 2: "P", 3: "P", 4: "P", 5: "P", 6: "P", 7: "N"}


def score_at(T):
    p = n = 0
    for r in range(1, 8):
        name = [o for o in order if o.startswith(f"ROUND {r}:")][0]
        s = sections[name]
        pt = s["lines"][-1]["start"] + s["lines"][-1]["dur"] * 0.6
        if T >= pt:
            if ROUND_WINNER[r] == "P": p += 1
            else: n += 1
    return p, n


def score_chip(c, T, x=1690, y=72):
    p, n = score_at(T)
    card(c, x - 190, y - 42, 380, 84, fill=WHITE, r=20, lw=4, sh=6)
    text(c, f"PAT {p}", x - 95, y + 14, MARKER, 42, BLUE)
    text(c, "–", x, y + 14, MARKER, 42, INK)
    text(c, f"NASH {n}", x + 100, y + 14, MARKER, 42, RED)


# ------------------------------------------------------------------ characters shortcuts
PX, NX, FY = 430, 1490, 830


def PAT(c, S, expr="smile", pose="idle", x=PX, y=FY, s=1.15, **kw):
    return figure(c, x, y, s, BLUE, "pat", expr, pose, talk=talk("PAT", S.T), t=S.T, facing=1, **kw)


def NASH(c, S, expr="smug", pose="idle", x=NX, y=FY, s=1.15, **kw):
    return figure(c, x, y, s, RED, "nash", expr, pose, talk=talk("NASH", S.T), t=S.T + 1.3, facing=-1, **kw)


def float_text(c, s, x, y, t0, t, color, size=70, rot=-0.08, dur=None, outline=WHITE):
    if t < t0 or (dur and t > t0 + dur): return
    p = appear(t, t0, 0.3)
    text(c, s, x, y, MARKER, size, color, outline=outline, outline_w=10, rot=rot, scale=p)


def plus_one(c, S, who):
    k = len(S.ls) - 1
    t0 = S.at(k, 0.6)
    if S.t < t0: return
    tt = S.t - t0
    x = PX if who == "P" else NX
    col = BLUE if who == "P" else RED
    a = clamp(1.4 - tt * 0.6)
    text(c, f"+1 {'PAT' if who == 'P' else 'NASH'}", x, 330 - tt * 40, MARKER, 80, col, outline=WHITE, outline_w=10,
         alpha=a, scale=appear(S.t, t0, 0.3))


# ------------------------------------------------------------------ scenes
def lesson(c, S, k, title, rows=(), tcol=BLUE, delay=0.15):
    """Dim the scene and pop a centred lesson card while narrator line k plays."""
    if S.t < S.L(k): return
    dim(c, 0.88 * fade(S.t, S.L(k), 0.4))
    p = appear(S.t, S.at(k, 0) + delay)
    if p <= 0: return
    h = 190 + len(rows) * 95
    y0 = 520 - h / 2
    c.save(); pop_at(c, 960, 520, p)
    card(c, 360, y0, 1200, h, r=30)
    text(c, title, 960, y0 + 120, MARKER, 74, tcol)
    for i, (s, ok) in enumerate(rows):
        a = fade(S.t, S.at(k, 0.25 + i * 0.25))
        if a <= 0: continue
        y = y0 + 215 + i * 95
        text(c, s, 960, y, HAND, 56, INK if ok is None else (GREEN if ok else RED), bold=True, alpha=a)
        if ok is not None:
            font(c, HAND, 56, True); w = text_w(c, s)
            mark(c, 960 + w / 2 + 50, y - 18, ok)
    c.restore()


def round_header(c, S, n, sub):
    round_box(c, f"ROUND {n}", 960, 140, appear(S.t, 0.15))
    if sub:
        text(c, sub, 960, 262, HAND, 46, INK, bold=True, alpha=fade(S.t, 0.45))


def scene_cold_open(c, S):
    p = appear(S.t, 0.1)
    text(c, "2 PINOY.", 560, 380, MARKER, 150, INK, scale=p)
    text(c, "1 PATRIOT.", 560, 540, MARKER, 150, BLUE, scale=appear(S.t, 0.6))
    PAT(c, S, "happy" if S.t > 1 else "smile", "flag", x=1250, prop="flag")
    NASH(c, S, "smug", "hips", x=1580)
    if S.t > S.L(1) - 0.1:
        # 7 rounds dots under the title
        text(c, "7 ROUNDS", 560, 660, MARKER, 56, INK, scale=appear(S.t, S.at(1, 0.05)))
        for i in range(7):
            q = appear(S.t, S.at(1, 0.12) + i * 0.12)
            cx = 230 + i * 110
            c.save(); pop_at(c, cx, 740, q)
            c.arc(cx, 740, 44, 0, 2 * math.pi); c.set_source_rgb(*INK); c.fill()
            text(c, str(i + 1), cx, 760, MARKER, 52, YELLOW)
            c.restore()
        if S.t > S.at(1, 0.6):
            ctext(c, [("PAT", BLUE), (" KA BA O ", INK), ("NASH?", RED)], 560, 870, MARKER, 60,
                  scale=appear(S.t, S.at(1, 0.6)))


def scene_meet(c, S):
    pill(c, "PAT", PX, 300, BLUE, 44, alpha=fade(S.t, S.at(0, 0.2)))
    pill(c, "NASH", NX, 300, RED, 44, alpha=fade(S.t, S.at(0, 0.6)))
    pe = "happy" if S.t < S.L(5) else "smile"
    pp = "wave" if S.on(1) else ("think" if S.t > S.L(5) else "idle")
    if S.t >= S.L(5): pe = "shock"
    PAT(c, S, pe, pp, alpha=fade(S.t, 0))
    ne = "smug"
    np_ = "hips"
    if S.on(2): np_ = "fist"
    if S.on(4): np_ = "point"
    NASH(c, S, ne, np_, crown=S.t > S.at(2, 0.4), alpha=fade(S.t, 0.2))
    if S.L(3) <= S.t < S.L(4):
        sp = appear(S.t, S.L(3))
        c.save(); pop_at(c, 900, 460, sp)
        card(c, 680, 330, 520, 260, r=30)
        for i, (lab, col) in enumerate([("sinigang", RED), ("OPM", BLUE), ("kakanin ni lola", GREEN)]):
            a = fade(S.t, S.at(3, 0.2 + i * 0.22))
            if a <= 0: continue
            heart(c, 735, 400 + i * 70, 22, col, fill=True)
            text(c, lab, 775, 414 + i * 70, HAND, 48, col, align="left", bold=True, alpha=a)
        c.restore()
    if S.L(4) <= S.t < S.L(5):
        c.save(); pop_at(c, 1000, 460, appear(S.t, S.L(4)))
        card(c, 720, 350, 560, 200, fill=WHITE, stroke=RED, r=30)
        text(c, "PINOY = PANALO", 1000, 430, MARKER, 54, GREEN)
        text(c, "HINDI PINOY = TALO", 1000, 505, MARKER, 48, RED, alpha=fade(S.t, S.at(4, 0.55)))
        c.restore()
    if S.t >= S.L(5):
        text(c, "?", 960, 560, MARKER, 200, YELLOW, outline=INK, outline_w=12, scale=appear(S.t, S.at(5, 0.1)))


def tv(c, x, y, p):
    c.save(); pop_at(c, x, y, p)
    card(c, x - 200, y - 130, 400, 250, fill=INK, stroke=INK, r=22, shadow=None)
    rrect(c, x - 175, y - 105, 350, 200, 10); c.set_source_rgb(0.08, 0.15, 0.32); c.fill()
    text(c, "FINAL", x, y - 50, SANS, 30, YELLOW, bold=True)
    text(c, "78  -  85", x, y + 30, SANS, 72, WHITE, bold=True)
    text(c, "PHI", x - 95, y + 75, SANS, 26, (0.6, 0.75, 1), bold=True)
    text(c, "OPP", x + 95, y + 75, SANS, 26, (1, 0.6, 0.6), bold=True)
    c.set_source_rgb(*INK); c.set_line_width(7)
    c.move_to(x - 70, y + 120); c.line_to(x - 110, y + 170); c.move_to(x + 70, y + 120); c.line_to(x + 110, y + 170); c.stroke()
    c.restore()


def scene_r1(c, S):
    round_header(c, S, 1, "Natalo ang Gilas")
    tv(c, 960, 560, appear(S.t, S.at(0, 0.6)))
    pe, pp = "sad", "sad"
    if S.t > S.at(1, 0.3): pe, pp = "happy", "fist"
    if S.t > S.L(3): pe, pp = "smile", "idle"
    PAT(c, S, pe, pp)
    ne, np_ = "smug", "idle"
    if S.t >= S.L(2): ne, np_ = "angry", "point"
    NASH(c, S, ne, np_)
    float_text(c, "LABAN!", 300, 380, S.at(1, 0.35), S.t, BLUE, 80)
    float_text(c, "DAYA!", 1600, 380, S.at(2, 0.1), S.t, RED, 90, rot=0.08)
    lesson(c, S, 3, "PAREHONG NALUNGKOT, PERO...", [("Si Pat, sumuporta", True), ("Si Nash, nanlait ng iba", False)], INK)
    plus_one(c, S, "P")


def phone_post(c, x, y, p, handle, msg, extra=None, w=430, h=560):
    c.save(); pop_at(c, x, y, p)
    card(c, x - w / 2, y - h / 2, w, h, fill=INK, stroke=INK, r=46, shadow=(0.5, 0.5, 0.5))
    rrect(c, x - w / 2 + 16, y - h / 2 + 16, w - 32, h - 32, 34); c.set_source_rgb(1, 1, 1); c.fill()
    c.arc(x - w / 2 + 62, y - h / 2 + 70, 22, 0, 2 * math.pi); c.set_source_rgb(0.4, 0.75, 0.6); c.fill()
    text(c, handle, x - w / 2 + 96, y - h / 2 + 80, SANS, 26, INK, align="left", bold=True)
    text_block(c, msg, x - w / 2 + 40, y - h / 2 + 150, w - 80, HAND, 40, INK, align="left")
    if extra: extra(c, x, y)
    c.restore()


def scene_r2(c, S):
    round_header(c, S, 2, "Foreign vlogger sa EDSA")

    def cars(c, x, y):
        for i, col in enumerate([YELLOW, (0.55, 0.8, 0.95), RED, (0.5, 0.85, 0.4)]):
            rrect(c, x - 170 + i * 88, y + 10, 76, 40, 10); c.set_source_rgb(*col); c.fill_preserve()
            c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()
            for wx in (14, 60):
                c.arc(x - 170 + i * 88 + wx, y + 52, 8, 0, 2 * math.pi); c.fill()
        if S.t >= S.L(1):
            q = appear(S.t, S.at(1, 0.3))
            c.save(); pop_at(c, x, y + 130, q)
            rrect(c, x - 150, y + 100, 300, 64, 32); c.set_source_rgb(*RED); c.fill()
            text(c, "BASH NATIN 'TO!", x, y + 143, SANS, 28, WHITE, bold=True)
            c.restore()

    phone_post(c, 960, 590, appear(S.t, S.at(0, 0.4)), "@wanderlust.vlogs", "Grabe ang traffic sa EDSA!", cars)
    ne, np_ = "smug", "idle"
    if S.on(1) or (S.t > S.L(1) and S.t < S.L(2)): ne, np_ = "angry", "point"
    NASH(c, S, ne, np_, prop="phone" if S.t > S.L(1) else None)
    pe, pp = "smile", "idle"
    if S.t >= S.L(2): pe, pp = "smile", "think"
    if S.t >= S.at(2, 0.5): pe, pp = "happy", "wave"
    PAT(c, S, pe, pp)
    if S.t >= S.at(2, 0.5):
        speech_bubble(c, "Try mo mag-jeep!", 360, 330, 380, 42, tail=(0.2, 1), p=appear(S.t, S.at(2, 0.5)))
    lesson(c, S, 3, "ANG PATRIOT...", [("Tinatanggap ang totoo", True), ("Para maayos ang problema", True)])
    plus_one(c, S, "P")


def rain(c, t, alpha=1):
    c.save(); c.set_source_rgba(0.35, 0.55, 0.9, 0.55 * alpha); c.set_line_width(4); c.set_line_cap(cairo.LINE_CAP_ROUND)
    rnd = random.Random(5)
    for i in range(70):
        x = rnd.uniform(160, W); sp = rnd.uniform(500, 800); y0 = rnd.uniform(0, H)
        y = (y0 + t * sp) % (H + 80) - 40
        c.move_to(x, y); c.line_to(x - 10, y + 34)
    c.stroke(); c.restore()


def water(c, level_y, t, alpha=1):
    c.save(); c.move_to(0, H)
    for x in range(0, W + 40, 40):
        c.line_to(x, level_y + math.sin(x / 90 + t * 2) * 10)
    c.line_to(W, H); c.close_path()
    c.set_source_rgba(0.38, 0.6, 0.92, 0.85 * alpha); c.fill_preserve()
    c.set_source_rgba(*INK, alpha); c.set_line_width(4); c.stroke(); c.restore()


def scene_r3(c, S):
    import random as _r
    round_header(c, S, 3, "Bumaha sa barangay")
    rain(c, S.t, fade(S.t, 0.3))
    lvl = 860 - 110 * ease_out(S.t / 3)
    # Nash: post then walk away
    nx = NX
    if S.t > S.at(1, 0.8): nx = NX + (S.t - S.at(1, 0.8)) * 500
    if nx < W + 200:
        NASH(c, S, "smug" if S.t < S.at(1, 0.6) else "happy", "phone", x=nx, prop="phone")
    if S.t >= S.L(1) and S.t < S.L(2) + 1:
        pill(c, "#ProudPinoy", 1500, 420, RED, 40, alpha=fade(S.t, S.at(1, 0.2)) * clamp((S.L(2) + 1 - S.t)))
    pe, pp, prop = "worried", "idle", None
    if S.t >= S.L(2): pe, pp, prop = "happy", "hold", "broom"
    PAT(c, S, pe, pp, prop=prop)
    if S.t >= S.at(2, 0.3):
        for i in range(3):
            q = fade(S.t, S.at(2, 0.3) + i * 0.3)
            mini(c, 760 + i * 170, 800, 0.62, body=GREY, expr="happy", pose="cheer" if i == 1 else "hold", t=S.T, alpha=q)
        float_text(c, "BAYANIHAN!", 960, 400, S.at(2, 0.25), S.t, BLUE, 96)
    water(c, lvl, S.T)
    lesson(c, S, 3, "PAGMAMAHAL SA BAYAN:", [("Hashtag lang", False), ("Gawa", True)])
    plus_one(c, S, "P")


def scene_r4(c, S):
    round_header(c, S, 4, "Pageant night")
    # stage + spotlight
    q = appear(S.t, S.at(0, 0.4))
    c.save(); pop_at(c, 960, 700, q)
    c.move_to(860, 300); c.line_to(1060, 300); c.line_to(1160, 820); c.line_to(760, 820); c.close_path()
    c.set_source_rgba(1, 0.93, 0.6, 0.55); c.fill()
    mini(c, 900, 820, 0.85, body=(0.6, 0.4, 0.8), expr="happy", pose="wave", t=S.T)
    mini(c, 1040, 820, 0.7, body=BLUE, expr="smile", pose="idle", t=S.T)
    # crown on winner + sashes
    c.save(); c.translate(900, 820 - 0.85 * 375)
    c.move_to(-30, 14); c.line_to(-34, -18); c.line_to(-14, 0); c.line_to(0, -24); c.line_to(14, 0); c.line_to(34, -18); c.line_to(30, 14); c.close_path()
    c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(3); c.stroke(); c.restore()
    pill(c, "WINNER", 900, 860, (0.6, 0.4, 0.8), 22)
    pill(c, "1st RUNNER-UP", 1060, 860, BLUE, 22)
    c.restore()
    ne, np_ = "smug", "idle"
    if S.t >= S.L(1): ne, np_ = "angry", "phone"
    NASH(c, S, ne, np_, prop="phone" if S.t >= S.L(1) else None)
    if S.t >= S.L(1):
        for i, msg in enumerate(["ROBBED!!", "LUTO 'YAN!", "ROBBED!!!", "SPAM SPAM"]):
            t0 = S.at(1, 0.15 + i * 0.18)
            if S.t >= t0:
                yy = 480 - (S.t - t0) * 50
                a = clamp(2.5 - (S.t - t0) * 0.5)
                pill(c, msg, 1480 + (i % 2) * 120 - 60, yy - i * 10, RED, 30, alpha=a)
    pe, pp = "smile", "idle"
    if S.t >= S.L(2): pe, pp = "happy", "clap"
    PAT(c, S, pe, pp)
    if S.t >= S.L(2):
        float_text(c, "CONGRATS!", 400, 380, S.at(2, 0.4), S.t, BLUE, 74)
        for i in range(3):
            t0 = S.at(2, 0.1 + i * 0.2)
            if S.t > t0:
                c.save(); heart(c, 300 + i * 90, 470 - (S.t - t0) * 40, 30, RED, fill=True); c.restore()
    lesson(c, S, 3, "ANG TUNAY NA PROUD...", [("Hindi kailangang mang-bash", True)])
    plus_one(c, S, "P")


def scene_r5(c, S):
    round_header(c, S, 5, "Balita: tensyon sa West Philippine Sea")
    # news card with sea + boat
    q = appear(S.t, S.at(0, 0.5))
    c.save(); pop_at(c, 960, 560, q)
    card(c, 700, 380, 520, 360, fill=(0.85, 0.93, 1), r=20)
    c.save(); rrect(c, 700, 380, 520, 360, 20); c.clip()
    c.move_to(700, 740)
    for x in range(700, 1240, 30): c.line_to(x, 600 + math.sin(x / 40 + S.T * 2) * 8)
    c.line_to(1220, 740); c.close_path(); c.set_source_rgb(0.3, 0.55, 0.85); c.fill()
    # boat
    bx = 960 + math.sin(S.T) * 10; by = 590 + math.sin(S.T * 2) * 5
    c.move_to(bx - 90, by); c.line_to(bx + 90, by); c.line_to(bx + 60, by + 40); c.line_to(bx - 60, by + 40); c.close_path()
    c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    c.move_to(bx, by); c.line_to(bx, by - 100); c.stroke()
    ph_flag(c, bx, by - 100, 80)
    c.restore()
    rrect(c, 700, 380, 520, 64, 16); c.set_source_rgb(*RED); c.fill()
    text(c, "BREAKING NEWS", 960, 425, SANS, 34, WHITE, bold=True)
    c.restore()
    ne, np_ = "smug", "idle"
    if S.t >= S.L(1): ne, np_ = "angry", "point"
    if S.t >= S.L(2): ne, np_ = "angry", "hips"
    NASH(c, S, ne, np_)
    if S.on(1):
        float_text(c, "KALABAN!", 1560, 345, S.at(1, 0.15), S.t, RED, 80, rot=0.08)
        pill(c, "UNFRIEND", 1720, 440, RED, 32, alpha=fade(S.t, S.at(1, 0.7)))
    pe, pp = "smile", "idle"
    if S.t >= S.L(2): pe, pp = "smile", "point"
    if S.t >= S.at(2, 0.55): pe, pp = "smile", "hold"
    PAT(c, S, pe, pp)
    if S.t >= S.at(2, 0.1) and S.t < S.at(2, 0.55):
        c.save(); pop_at(c, 430, 330, appear(S.t, S.at(2, 0.1)))
        card(c, 220, 230, 420, 200, r=20)
        text(c, "2016 ARBITRAL RULING", 430, 300, SANS, 28, INK, bold=True)
        text(c, "PABOR SA PILIPINAS", 430, 360, MARKER, 38, BLUE)
        check(c, 430, 395, 40, GREEN, 6, p=fade(S.t, S.at(2, 0.25), 0.5))
        c.restore()
    if S.t >= S.at(2, 0.55):
        # exchange student appears next to Pat
        mini(c, 620, 840, 0.72, body=(0.95, 0.6, 0.15), expr="worried" if S.t < S.L(3) else "happy",
             pose="idle", t=S.T, alpha=fade(S.t, S.at(2, 0.55)))
        pill(c, "estudyante lang", 620, 520, GREY, 28, alpha=fade(S.t, S.at(2, 0.6)))
    lesson(c, S, 3, "ANG KALABAN:", [("Ang maling gawain", True), ("Hindi ang ordinaryong tao", None)], INK, delay=0.3)
    plus_one(c, S, "P")


def scene_r6(c, S):
    round_header(c, S, 6, "Election season")

    def viral(c, x, y):
        text(c, "VIRAL  •  12K shares", x - 150, y + 60, SANS, 24, RED, align="left", bold=True)
        rrect(c, x - 150, y + 110, 300, 56, 28); c.set_source_rgb(*BLUE); c.fill()
        text(c, "SHARE", x, y + 148, SANS, 28, WHITE, bold=True)

    showphone = S.t < S.L(3)
    if showphone:
        phone_post(c, 960, 590, appear(S.t, S.L(1)), "@balita.ngayon.24", "\"SIKRETO NG GOBYERNO, IBINUNYAG!\"", viral)
        if S.t >= S.at(2, 0.35):
            p = appear(S.t, S.at(2, 0.35))
            text(c, "WALANG SOURCE", 960, 560, MARKER, 56, RED, outline=WHITE, outline_w=8, rot=-0.18, scale=p)
        if S.t >= S.at(2, 0.75):
            p = appear(S.t, S.at(2, 0.75))
            c.save(); pop_at(c, 960, 680, p); c.translate(960, 680); c.rotate(-0.12)
            rrect(c, -150, -60, 300, 120, 14); c.set_source_rgb(*RED); c.set_line_width(10); c.stroke()
            text(c, "FAKE", 0, 34, MARKER, 96, RED); c.restore()
    ne, np_ = "smug", "idle"
    if S.t >= S.L(1): ne, np_ = "happy", "phone"
    if S.t >= S.L(3): ne, np_ = "angry", "point"
    if S.t >= S.L(4): ne, np_ = "worried", "idle"
    NASH(c, S, ne, np_, prop="phone" if S.L(1) <= S.t < S.L(3) else None)
    pe, pp, prop = "smile", "idle", None
    if S.t >= S.L(2): pe, pp, prop = "smile", "hold", "glass"
    if S.t >= S.L(3): pe, pp, prop = "worried", "idle", None
    if S.t >= S.L(4): pe, pp = "smile", "hold"
    PAT(c, S, pe, pp, prop=prop)
    if S.on(3):
        float_text(c, "TRAYDOR!", 1450, 380, S.at(3, 0.3), S.t, RED, 90, rot=0.08)
    if S.t >= S.L(4):
        q = appear(S.t, S.at(4, 0.45))
        c.save(); pop_at(c, 960, 560, q)
        for i, (lab, col) in enumerate([("A", BLUE), ("B", RED)]):
            bx = 820 + i * 280
            rrect(c, bx - 80, 520, 160, 150, 12); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
            c.rectangle(bx - 50, 510, 100, 14); c.set_source_rgb(*INK); c.fill()
            text(c, lab, bx, 625, MARKER, 70, col)
        heart(c, 960, 600, 40, RED, fill=True)
        text(c, "Pilipino ka pa rin", 960, 760, HAND, 52, INK, bold=True)
        c.restore()
    lesson(c, S, 5, "ANG PATRIOT, MAHAL...", [("ang bayan", True), ("pati ang kababayang iba ang opinyon", True)])
    plus_one(c, S, "P")


def shoe(c, x, y, s, col, label, labcol):
    if s <= 0.001: return
    c.save(); c.translate(x, y); c.scale(s, s)
    c.move_to(-110, 20); c.curve_to(-110, -40, -60, -50, -40, -60); c.line_to(10, -60); c.curve_to(30, -20, 80, -20, 110, 0)
    c.line_to(110, 30); c.line_to(-110, 30); c.close_path()
    c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    c.rectangle(-110, 22, 220, 14); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    c.restore()
    pill(c, label, x, y + 90 * s, labcol, 26)


def scene_r7(c, S):
    round_header(c, S, 7, "")
    text(c, "TWIST!", 960, 300, MARKER, 90, YELLOW, outline=INK, outline_w=10, rot=0.05, scale=appear(S.t, S.at(0, 0.6)))
    if S.t >= S.L(1):
        shoe(c, 820, 560, appear(S.t, S.at(1, 0.3)), (0.85, 0.85, 0.85), "IMPORTED", GREY)
    if S.t >= S.L(2):
        q = appear(S.t, S.at(2, 0.15))
        c.save(); pop_at(c, 1100, 560, q); shoe(c, 1100, 560, 1.1, (0.55, 0.32, 0.15), "GAWANG MARIKINA", GREEN); c.restore()
        if S.t >= S.at(2, 0.45):
            text(c, "WORLD-CLASS!", 1100, 430, MARKER, 56, GREEN, outline=WHITE, outline_w=8, scale=appear(S.t, S.at(2, 0.45)))
    pe, pp = "smug", "idle"
    if S.t >= S.L(1): pe, pp = "smug", "hips"
    if S.t >= S.L(2): pe, pp = "shock", "idle"
    if S.t >= S.L(3): pe, pp = "happy", "shrug"
    PAT(c, S, pe, pp)
    ne, np_ = "smug", "idle"
    if S.t >= S.L(2): ne, np_ = "happy", "point"
    if S.t >= S.L(4): ne, np_ = "happy", "cheer"
    NASH(c, S, ne, np_, y=FY - (abs(math.sin(S.T * 6)) * 25 if S.t >= S.L(4) else 0))
    lesson(c, S, 4, "POINT FOR NASH!", [("Mahalin ang sariling gawa", True), ("= healthy nationalism", None)], RED, delay=0.05)
    if S.t >= S.L(4):
        NASH(c, S, "happy", "cheer", x=1720, y=FY + 40, s=0.85,
             alpha=fade(S.t, S.L(4)))
    plus_one(c, S, "N")


def def_card(c, x, y, w, title, col, items, t, starts, icon="heart"):
    h = 150 + len(items) * 72
    card(c, x, y, w, h, r=26, lw=5)
    if icon == "heart": heart(c, x + 60, y + 72, 34, col, lw=5)
    else:
        c.arc(x + 60, y + 62, 26, 0, 2 * math.pi); c.set_source_rgb(*col); c.set_line_width(5); c.stroke()
    text(c, title, x + 105, y + 88, MARKER, 62, col, align="left")
    for i, (it, st) in enumerate(zip(items, starts)):
        a = fade(t, st)
        if a <= 0: continue
        icol = INK
        if isinstance(it, tuple): it, icol = it
        c.arc(x + 58, y + 158 + i * 72, 6, 0, 2 * math.pi); c.set_source_rgba(*icol, a); c.fill()
        text(c, it, x + 80, y + 172 + i * 72, HAND, 44, icol, align="left", bold=True, alpha=a)


def scene_pinagkaiba(c, S):
    if S.t < S.L(1) + 0.3:
        p = appear(S.t, 0.2)
        text(c, "ANO ANG", 960, 420, MARKER, 130, INK, scale=p)
        text(c, "PINAGKAIBA?", 960, 590, MARKER, 160, YELLOW, outline=INK, outline_w=12, scale=appear(S.t, 0.5), rot=-0.02)
        return
    a = fade(S.t, S.L(1))
    def_card(c, 190, 90, 780, "PATRIOTISM", BLUE,
             ["Pagmamahal sa bansa", "sa tao, kultura at values nito", "Proud, pero inaamin ang mali", "Kumikilos para ayusin"],
             S.t, [S.at(1, 0.05), S.at(1, 0.3), S.at(1, 0.55), S.at(1, 0.8)])
    if S.t >= S.L(2) - 0.2:
        def_card(c, 1000, 90, 760, "NATIONALISM", RED,
                 ["Pagkakakilanlan at pagkakaisa", "Interes at kalayaan ng bansa",
                  ("\"Kami lang ang magaling\"", RED), ("= EXTREME nationalism", RED)],
                 S.t, [S.at(2, 0.05), S.at(2, 0.3), S.at(2, 0.6), S.at(2, 0.8)], icon="circle")
    if S.t >= S.L(3):
        NASH(c, S, "shock" if S.t < S.L(4) else "smile", "shrug", x=1450, y=920, s=0.8)
        text(c, "?", 1560, 640, MARKER, 110, RED, scale=appear(S.t, S.at(3, 0.1)))
    if S.t >= S.L(4):
        text(c, "HINDI PALAGI!", 760, 800, MARKER, 130, YELLOW, outline=INK, outline_w=12, rot=-0.04,
             scale=appear(S.t, S.L(4)))


def scene_history(c, S):
    # timeline
    events = [("1872", "GOMBURZA", 0), ("1887", "NOLI ME TÁNGERE", 1), ("1892", "KATIPUNAN", 3), ("1898", "KALAYAAN", 3.5)]
    y = 600
    if S.t < S.L(4):
        p = fade(S.t, 0.1, 0.8)
        c.set_source_rgb(*INK); c.set_line_width(8); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(260, y); c.line_to(260 + (1660 - 260) * p, y); c.stroke()
        xs = [380, 780, 1180, 1560]
        starts = [S.at(0, 0.0), S.at(1, 0.1), S.at(3, 0.05), S.at(3, 0.5)]
        for (yr, lab, _), x, st in zip(events, xs, starts):
            q = appear(S.t, st)
            if q <= 0: continue
            c.save(); pop_at(c, x, y, q)
            c.arc(x, y, 26, 0, 2 * math.pi); c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
            text(c, yr, x, y + 100, MARKER, 66, INK)
            text(c, lab, x, y + 160, HAND, 40, RED if yr == "1872" else BLUE, bold=True)
            c.restore()
            # icon above
            c.save(); pop_at(c, x, y - 170, q)
            if yr == "1872":
                for i in range(3):
                    mini(c, x - 90 + i * 90, y - 50, 0.42, body=INK, expr="sad", t=S.T)
            elif yr == "1887":
                c.translate(x, y - 180); c.rotate(-0.08)
                rrect(c, -80, -100, 160, 200, 8); c.set_source_rgb(0.55, 0.12, 0.12); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
                text(c, "NOLI", 0, -20, MARKER, 44, YELLOW); text(c, "ME", 0, 26, MARKER, 34, YELLOW)
                text(c, "TÁNGERE", 0, 70, MARKER, 30, YELLOW)
                if S.t >= S.L(2):
                    heart(c, 95, -95, 30, RED, fill=True)
            elif yr == "1892":
                c.translate(x - 90, y - 270)
                c.rectangle(0, 0, 180, 100); c.set_source_rgb(*RED); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
                text(c, "K K K", 90, 68, MARKER, 52, WHITE)
                c.move_to(0, 0); c.line_to(0, 230); c.set_line_width(6); c.stroke()
            else:
                ph_flag(c, x - 90, y - 260, 180, S.T)
            c.restore()
        if S.t < S.L(1):
            text(c, "\"Bakit tayo inaapi sa sarili nating bayan?\"", 960, 210, HAND, 54, INK, bold=True,
                 alpha=fade(S.t, S.at(0, 0.6)))
        elif S.t < S.L(3):
            text(c, "Inamin ang mali, kasi mahal ang bayan.", 960, 210, HAND, 54, BLUE, bold=True,
                 alpha=fade(S.t, S.L(2)))
        else:
            text(c, "June 12, 1898 · Kawit, Cavite", 960, 210, HAND, 54, INK, bold=True, alpha=fade(S.t, S.at(3, 0.55)))
        text(c, "BAKIT MAY NATIONALISM?", 960, 120, MARKER, 70, INK, scale=appear(S.t, 0.05))
        return
    # Rizal & Bonifacio (like original)
    text(c, "NATIONALISTS!", 960, 160, MARKER, 110, YELLOW, outline=INK, outline_w=12, scale=appear(S.t, S.L(4)), rot=-0.03)
    sun(c, 960, 560, 110, YELLOW, S.T)
    figure(c, 700, 850, 1.1, INK, "rizal", "smile", "point", t=S.T, facing=1, alpha=fade(S.t, S.L(4)))
    figure(c, 1220, 850, 1.1, WHITE, "boni", "happy", "fist", t=S.T + 1, facing=-1, prop="bolo", alpha=fade(S.t, S.L(4)))
    for x, name in [(700, "José Rizal"), (1220, "Andrés Bonifacio")]:
        card(c, x - 150, 870, 300, 64, r=12, lw=4, sh=4, alpha=fade(S.t, S.at(4, 0.1)))
        text(c, name, x, 914, HAND, 38, INK, bold=True, alpha=fade(S.t, S.at(4, 0.1)))
    if S.t >= S.at(4, 0.5):
        pill(c, "para sa malayang Pilipinas", 960, 290, BLUE, 34, alpha=fade(S.t, S.at(4, 0.5)))
    if S.t >= S.at(4, 0.75):
        pill(c, "hindi para mang-api ng iba", 960, 365, RED, 34, alpha=fade(S.t, S.at(4, 0.75)))


def unites_divides(c, S, t0):
    a = fade(S.t, t0)
    text(c, "HEALTHY NATIONALISM", 600, 260, MARKER, 56, INK, alpha=a)
    text(c, "UNITES", 600, 350, MARKER, 90, GREEN, alpha=fade(S.t, t0 + 0.3))
    heart(c, 600, 430, 40, RED, lw=5)
    cols = [BLUE, RED, GREEN, YELLOW, (0.5, 0.3, 0.8)]
    for i in range(5):
        x = 360 + i * 120
        mini(c, x, 720, 0.55, body=cols[i], expr="happy", pose="idle", t=S.T, alpha=fade(S.t, t0 + 0.2 + i * 0.08))
    c.set_source_rgba(*INK, a); c.set_line_width(6)
    c.move_to(360, 720 - 0.55 * 225); c.line_to(840, 720 - 0.55 * 225); c.stroke()
    text(c, "EXTREME NATIONALISM", 1330, 260, MARKER, 56, INK, alpha=fade(S.t, t0 + 1.2))
    text(c, "DIVIDES", 1330, 350, MARKER, 90, RED, alpha=fade(S.t, t0 + 1.5))
    sep = 40 * ease_out((S.t - t0 - 1.5) / 0.8) if S.t > t0 + 1.5 else 0
    for i in range(6):
        x = 1070 + i * 104 + (sep if i >= 3 else -sep)
        mini(c, x, 720, 0.5, body=GREY, expr="sad", pose="idle", t=S.T, alpha=fade(S.t, t0 + 1.3))
    if S.t > t0 + 1.6:
        c.set_source_rgb(*RED); c.set_line_width(7)
        c.move_to(1330, 430); c.line_to(1305, 500); c.line_to(1350, 560); c.line_to(1310, 630); c.line_to(1340, 720); c.stroke()


def scene_sumobra(c, S):
    if S.t < S.L(1):
        c.save(); c.set_source_rgba(0.25, 0.25, 0.28, 0.25 * fade(S.t, 0.1)); c.paint(); c.restore()
        p = appear(S.t, S.at(0, 0.15))
        c.save(); pop_at(c, 960, 480, p)
        card(c, 460, 260, 1000, 420, fill=(0.2, 0.2, 0.22), stroke=INK, r=26)
        text(c, "WORLD WAR II", 960, 380, MARKER, 100, WHITE)
        text(c, "Extreme nationalism = digmaan", 960, 480, HAND, 50, YELLOW, bold=True, alpha=fade(S.t, S.at(0, 0.3)))
        text(c, "1942–1945: Japanese occupation", 960, 570, HAND, 48, WHITE, bold=True, alpha=fade(S.t, S.at(0, 0.6)))
        text(c, "ng Pilipinas", 960, 630, HAND, 48, WHITE, bold=True, alpha=fade(S.t, S.at(0, 0.6)))
        c.restore()
        return
    if S.t < S.L(5):
        text(c, "3 SENYALES NA SUMOSOBRA NA", 960, 140, MARKER, 72, RED, scale=appear(S.t, S.L(1)))
        items = ["Laging sinisisi ang ibang lahi", "Galit agad kapag may pumuna", "\"Kung hindi ka kasama, kalaban ka\""]
        for i, it in enumerate(items):
            st = S.L(2 + i)
            q = appear(S.t, st)
            if q <= 0: continue
            y = 250 + i * 150
            c.save(); pop_at(c, 760, y + 55, q)
            card(c, 230, y, 1060, 115, fill=(1, 0.95, 0.85), stroke=RED, r=20)
            # warning triangle
            c.move_to(300, y + 90); c.line_to(340, y + 22); c.line_to(380, y + 90); c.close_path()
            c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
            text(c, "!", 340, y + 84, MARKER, 46, INK)
            text(c, f"{i + 1}. {it}", 410, y + 75, HAND, 46, INK, align="left", bold=True)
            c.restore()
        NASH(c, S, "nervous" if S.t >= S.L(4) else "smug", "idle", x=1560, y=880, s=1.0,
             sweat=S.t >= S.L(3))
        return
    if S.t < S.L(6):
        NASH(c, S, "nervous", "shrug", x=1400, y=860, s=1.1, sweat=True)
        PAT(c, S, "smile", "wave", x=520, y=860, s=1.1)
        heart(c, 960, 420, 60, RED, fill=True)
        return
    unites_divides(c, S, S.L(6))
    if S.t >= S.L(7):
        dim(c, 0.95 * fade(S.t, S.L(7)))
        NASH(c, S, "happy", "cheer", x=960, y=850, s=1.2, alpha=fade(S.t, S.L(7)))
        for i in range(5):
            t0 = S.at(7, 0.2 + i * 0.1)
            if S.t > t0:
                heart(c, 760 + i * 100, 330 - (S.t - t0) * 30, 30, RED, fill=True)
        text(c, "Proud, nang hindi nangmamaliit", 960, 230, MARKER, 60, BLUE, scale=appear(S.t, S.at(7, 0.5)))


def scene_quiz(c, S):
    ctext(c, [("QUICK QUIZ: ", INK), ("PAT", BLUE), (" O ", INK), ("NASH?", RED)], 960, 140, MARKER, 80,
          scale=appear(S.t, 0.1))
    qs = [("Sinabi mong \"lahat ng foreigner, mayayabang.\"", "NASH", RED),
          ("Nag-volunteer ka sa relief operations pagkatapos ng bagyo.", "PAT", BLUE),
          ("Bumili ka ng gawang lokal, pero hindi mo nilait ang imported.", "PAT", BLUE),
          ("\"Ganyan talaga ang Pinoy, wala nang pag-asa.\"", "SUMUKO", GREY),
          ("Nagsuot ka ng barong sa graduation abroad, at in-explain mo ito.", "PAT", BLUE)]
    k = None
    for i in range(5):
        if S.t >= S.L(1 + i) - 0.2: k = i
    if S.t >= S.L(6) - 0.2:
        # ending of quiz: comment prompt
        q = appear(S.t, S.L(6))
        c.save(); pop_at(c, 960, 520, q)
        card(c, 560, 380, 800, 260, r=30)
        text(c, "Ilan ang nakuha mo?", 960, 480, MARKER, 70, INK)
        text(c, "I-comment mo!", 960, 580, HAND, 64, BLUE, bold=True)
        c.restore()
        PAT(c, S, "happy", "wave", x=330, y=900, s=0.9)
        NASH(c, S, "happy", "wave", x=1600, y=900, s=0.9)
        return
    if k is None:
        PAT(c, S, "happy", "idle", x=660, y=850)
        NASH(c, S, "smug", "idle", x=1260, y=850)
        return
    q, ans, col = qs[k]
    t0 = S.L(1 + k)
    p = appear(S.t, t0)
    c.save(); pop_at(c, 960, 430, p)
    card(c, 360, 260, 1200, 330, r=30)
    text(c, f"#{k + 1}", 450, 340, MARKER, 64, YELLOW, outline=INK, outline_w=8)
    text_block(c, q, 1000, 360, 950, HAND, 56, INK, bold=True)
    c.restore()
    # answer after the "[short pause]"
    ta = QUIZ_ANS[k] - S.s["start"]
    if S.t >= ta:
        pa = appear(S.t, ta)
        c.save(); c.translate(1420, 600); c.rotate(-0.12); pop_at(c, 0, 0, pa)
        rrect(c, -160, -60, 320, 120, 14); c.set_source_rgb(*col); c.set_line_width(10); c.stroke()
        text(c, ans, 0, 34, MARKER, 86 if ans != "SUMUKO" else 66, col); c.restore()
    if ans == "PAT":
        PAT(c, S, "happy" if S.t >= ta else "smile", "cheer" if S.t >= ta else "idle", x=600, y=930, s=0.85)
    elif ans == "NASH":
        figure(c, 600, 930, 0.85, RED, "nash", "angry" if S.t >= ta else "smug", "point" if S.t >= ta else "idle",
               talk=0, t=S.T, facing=1)
    else:
        mini(c, 600, 930, 0.85, body=GREY, expr="sad", pose="sad", t=S.T)


def scene_cta(c, S):
    ctext(c, [("PARA SA ", INK), ("KABATAANG ", BLUE), ("PILIPINO", RED)], 960, 190, MARKER, 84,
          scale=appear(S.t, 0.1))
    items = [("", "Bumoto nang matalino", "Kilalanin ang kandidato, hindi lang ang kanta"),
             ("", "Suportahan ang gawang lokal", "Trabaho para sa kapwa Pilipino"),
             ("", "Mag-fact-check bago mag-share", "Isang click, malaking epekto"),
             ("", "Respetuhin ang ibang lahi", "Hindi kabawasan ng pagmamahal sa bayan")]
    for i, (ic, a, b) in enumerate(items):
        st = S.L(1 + i)
        q = appear(S.t, st)
        if q <= 0: continue
        y = 300 + i * 150
        c.save(); pop_at(c, 960, y + 60, q)
        card(c, 360, y, 1200, 125, r=22)
        text(c, a, 420, y + 60, HAND, 50, INK, align="left", bold=True)
        text(c, b, 420, y + 105, HAND, 34, (0.4, 0.4, 0.4), align="left", bold=True, alpha=fade(S.t, S.at(1 + i, 0.45)))
        rrect(c, 1450, y + 28, 70, 70, 12); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
        check(c, 1485, y + 64, 50, GREEN, 8, p=fade(S.t, S.at(1 + i, 0.3), 0.5))
        c.restore()


def scene_ending(c, S):
    if S.t < S.L(3) + 0.2:
        PAT(c, S, "happy" if S.t >= S.L(1) else "smile", "flag", x=820, y=870, s=1.2, prop="flag")
        NASH(c, S, "happy" if S.t >= S.L(1) else "smile", "flagL", x=1100, y=870, s=1.2)
        if S.t < S.L(1):
            text(c, "Ang tunay na pagmamahal sa bayan,", 960, 200, HAND, 56, INK, bold=True, alpha=fade(S.t, S.at(0, 0.05)))
            text(c, "hindi lang sinasabi...", 960, 280, HAND, 56, INK, bold=True, alpha=fade(S.t, S.at(0, 0.6)))
        else:
            banner(c, "GINAGAWA!", 960, 220, appear(S.t, S.L(1)), RED, BLUE, 130)
            confetti(c, S.t, S.L(1))
        return
    # end card
    confetti(c, S.t, S.L(1))
    q = appear(S.t, S.L(3))
    c.save(); pop_at(c, 960, 330, q)
    text(c, "IKAW,", 960, 230, MARKER, 96, INK)
    ctext(c, [("PAT", BLUE), (" KA BA O ", INK), ("NASH?", RED)], 960, 370, MARKER, 110)
    c.restore()
    PAT(c, S, "happy", "wave", x=420, y=860, s=1.0)
    NASH(c, S, "happy", "wave", x=1500, y=860, s=1.0)
    if S.t >= S.at(3, 0.2):
        p = appear(S.t, S.at(3, 0.2))
        c.save(); pop_at(c, 960, 520, p)
        rrect(c, 800, 470, 320, 96, 48); c.set_source_rgb(*RED); c.fill()
        text(c, "SUBSCRIBE", 960, 534, SANS, 40, WHITE, bold=True)
        c.restore()
    if S.t >= S.at(3, 0.5):
        a = fade(S.t, S.at(3, 0.5))
        card(c, 610, 640, 700, 170, fill=INK, stroke=INK, r=24, alpha=a)
        text(c, "A VIDEO BY SVEN LAURENO", 960, 715, MARKER, 46, WHITE, alpha=a)
        text(c, "Patriotism vs. Nationalism", 960, 772, HAND, 36, YELLOW, bold=True, alpha=a)


SCENES = {
    "COLD OPEN": scene_cold_open, "MEET PAT & NASH": scene_meet,
    "ROUND 1": scene_r1, "ROUND 2": scene_r2, "ROUND 3": scene_r3, "ROUND 4": scene_r4,
    "ROUND 5": scene_r5, "ROUND 6": scene_r6, "ROUND 7": scene_r7,
    "ANO ANG PINAGKAIBA?": scene_pinagkaiba, "BAKIT MAY NATIONALISM": scene_history,
    "KAPAG SUMOBRA": scene_sumobra, "QUICK QUIZ": scene_quiz, "PARA SA KABATAANG": scene_cta, "ENDING": scene_ending,
}


def scene_fn(name):
    for k, f in SCENES.items():
        if name.startswith(k): return f
    raise KeyError(name)


# ------------------------------------------------------------------ captions
def caption_chunks(line):
    txt = re.sub(r"\[[^\]]*\]", "", line["text"]).replace("  ", " ").strip()
    words = txt.split()
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= 7 or (re.search(r"[.!?:]$", w) and len(cur) >= 3) or (w.endswith(",") and len(cur) >= 5):
            chunks.append(" ".join(cur)); cur = []
    if cur:
        if chunks and len(cur) <= 2: chunks[-1] += " " + " ".join(cur)
        else: chunks.append(" ".join(cur))
    tot = sum(len(c) for c in chunks)
    out, acc = [], 0
    for ch in chunks:
        s = line["start"] + line["dur"] * acc / tot
        acc += len(ch)
        out.append((s, line["start"] + line["dur"] * acc / tot, ch))
    return out


CAPS = []
for x in ALL:
    if x["id"] == 72: continue
    for s, e, ch in caption_chunks(x):
        CAPS.append((s, e, ch, "PAT & NASH" if x["id"] == 71 else x["spk"]))


def draw_caption(c, T):
    for s, e, ch, spk in CAPS:
        if s <= T < e + 0.15:
            y = 1010
            font(c, SANS, 50, bold=True)
            w = text_w(c, ch)
            c.save(); rrect(c, 960 - w / 2 - 28, y - 52, w + 56, 74, 18); c.set_source_rgba(*PAPER, 0.85); c.fill(); c.restore()
            text(c, ch, 960, y, SANS, 50, INK, bold=True)
            if spk in ("PAT", "NASH", "PAT & NASH"):
                col = BLUE if spk == "PAT" else RED if spk == "NASH" else (0.45, 0.2, 0.6)
                pill(c, spk, 960, y - 84, col, 30)
            return


# ------------------------------------------------------------------ frame
TRANS = 0.45


def section_at(T):
    cur = order[0]
    for n in order:
        if sections[n]["start"] <= T: cur = n
    return cur


def draw_frame(c, T):
    paint_bg(c)
    name = section_at(T)
    i = order.index(name)
    st = sections[name]["start"]
    if i > 0 and T < st + TRANS:
        e = ease_in_out((T - st) / TRANS)
        prevn = order[i - 1]
        c.save(); c.translate(-W * e, 0); scene_fn(prevn)(c, Sec(prevn, T)); _overlays(c, prevn, T); c.restore()
        c.save(); c.translate(W * (1 - e), 0); scene_fn(name)(c, Sec(name, T)); _overlays(c, name, T); c.restore()
    else:
        scene_fn(name)(c, Sec(name, T)); _overlays(c, name, T)
    draw_caption(c, T)


def _overlays(c, name, T):
    if name.startswith("ROUND"):
        score_chip(c, T)


# ------------------------------------------------------------------ audio mix
def sfx_pop(n=0.09):
    tt = np.arange(int(SR * n)) / SR
    return (np.sin(2 * np.pi * (500 + 900 * tt / n) * tt) * np.exp(-tt * 40) * 0.35).astype(np.float32)


def sfx_ding():
    tt = np.arange(int(SR * 0.7)) / SR
    s = (np.sin(2 * np.pi * 1318 * tt) + 0.5 * np.sin(2 * np.pi * 1976 * tt)) * np.exp(-tt * 6)
    return (s * 0.22).astype(np.float32)


def sfx_whoosh():
    rnd = np.random.default_rng(1)
    n = int(SR * 0.35); tt = np.arange(n) / SR
    noise = rnd.standard_normal(n)
    # crude band-pass by moving average difference
    k = np.ones(30) / 30
    lp = np.convolve(noise, k, "same")
    env = np.sin(np.pi * tt / tt[-1]) ** 2
    return (lp * env * 0.25).astype(np.float32)


def build_audio(path):
    n = int((TOTAL + 1) * SR)
    vo = np.zeros(n, np.float32); fx = np.zeros(n, np.float32)

    def add(buf, a, t):
        i = int(t * SR); j = min(n, i + len(a)); buf[i:j] += a[: j - i]

    for x in ALL:
        add(vo, clips[x["id"]] * (0.85 if x["id"] in (71, 72) else 1.0), x["start"])
    for k, name in enumerate(order):
        st = sections[name]["start"]
        if k: add(fx, sfx_whoosh(), st)
        if name.startswith("ROUND"):
            add(fx, sfx_pop(), st + 0.15)
            last = sections[name]["lines"][-1]
            add(fx, sfx_ding(), last["start"] + last["dur"] * 0.6)
    # background music: loop with crossfades, ducked under the voice
    mpath = f"{ROOT}/audio/music_little_grin.mp3"
    music = np.zeros(n, np.float32)
    if os.path.exists(mpath):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mpath, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                             capture_output=True, check=True).stdout
        m = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        m = m[: int(SR * 109.0)]   # the track fades out after ~109 s: loop only the full-level part
        xf = int(SR * 1.5); pos = 0
        ramp = np.linspace(0, 1, xf, dtype=np.float32)
        while pos < n:
            seg = m.copy()
            if pos > 0: seg[:xf] *= ramp
            seg[-xf:] *= ramp[::-1]
            j = min(n, pos + len(seg)); music[pos:j] += seg[: j - pos]
            pos += len(m) - xf
        win = int(SR * 0.25)
        env = np.sqrt(np.convolve(vo ** 2, np.ones(win) / win, "same"))
        speech = np.clip(env * 12, 0, 1)
        k = np.ones(int(SR * 0.4)) / int(SR * 0.4)
        speech = np.convolve(speech, k, "same")
        gain = 0.34 - 0.20 * speech
        fade_in = np.clip(np.arange(n) / (SR * 1.5), 0, 1)
        fade_out = np.clip((n - np.arange(n)) / (SR * 4), 0, 1)
        music *= gain * fade_in * fade_out
    mix = vo + fx * 0.8 + music
    pk = np.abs(mix).max()
    if pk > 0.98: mix *= 0.98 / pk
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


# ------------------------------------------------------------------ main
def render_range(f0, f1, out):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(surf)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                          "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        c.save(); draw_frame(c, f / FPS); c.restore()
        surf.flush()
        p.stdin.write(surf.get_data())
    p.stdin.close(); p.wait()


if __name__ == "__main__":
    mode = sys.argv[1]
    print(f"total {TOTAL:.1f}s  ({TOTAL / 60:.2f} min)")
    if mode == "timeline":
        for n in order:
            s = sections[n]; print(f"{s['start']:7.2f}-{s['end']:7.2f}  {n}")
    elif mode == "preview":
        os.makedirs(f"{ROOT}/preview", exist_ok=True)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        for a in sys.argv[2:]:
            T = float(a); c = cairo.Context(surf); draw_frame(c, T)
            surf.write_to_png(f"{ROOT}/preview/t{T:07.2f}.png")
    elif mode == "video":
        from multiprocessing import Process
        nw = int(sys.argv[2]) if len(sys.argv) > 2 else 4
        os.makedirs(f"{ROOT}/out/parts", exist_ok=True)
        nf = int(TOTAL * FPS)
        edges = [nf * i // nw for i in range(nw + 1)]
        ps = [Process(target=render_range, args=(edges[i], edges[i + 1], f"{ROOT}/out/parts/p{i}.mp4")) for i in range(nw)]
        [p.start() for p in ps]; [p.join() for p in ps]
        build_audio(f"{ROOT}/out/mix.wav")
        with open(f"{ROOT}/out/parts/list.txt", "w") as fh:
            for i in range(nw): fh.write(f"file 'p{i}.mp4'\n")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{ROOT}/out/parts/list.txt",
                        "-i", f"{ROOT}/out/mix.wav", "-c:v", "copy",
                        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-shortest", f"{ROOT}/out/patriot_vs_nationalist_youtube.mp4"], check=True)
        print("done")
