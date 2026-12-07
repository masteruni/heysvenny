"""Alam mo ba? #9 TikTok renderer (1080x1920), same doodle style as EP1.

usage: python3 render.py timeline | preview <secs...> | check | video [workers]
"""
import json, math, os, re, subprocess, sys, wave, random
import numpy as np
import cairo

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "..", "youtube-patriot"))
import engine as E
from engine import (back_out, INK, BLUE, RED, YELLOW, GREEN, GREY, WHITE, PAPER, MARKER, HAND, SANS, text, ctext, card, rrect,
                    pill, check, cross, heart, round_box, banner, figure, mini, appear, fade, ease_out, ease_in_out,
                    clamp, pop_at, dim, wrap, text_w, font, confetti, speech_bubble, text_block)

E.set_canvas(1080, 1920)
W, H = 1080, 1920
FPS = 30
SR = 44100
PURPLE = (0.47, 0.27, 0.78)
DGREEN = (0.13, 0.55, 0.28)
lines = json.load(open(f"{ROOT}/lines.json"))


# ------------------------------------------------------------------ audio
SPEED = 1.0    # natural pacing, like the first (viral) video


def read_wav(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p] + (["-af", f"atempo={SPEED}"] if SPEED != 1.0 else []) + ["-ac", "1", "-ar", str(SR),
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def _runs(a, thr_db=-38):
    hop = SR // 100; n = len(a) // hop
    db = 20 * np.log10(np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
    runs, s = [], None
    for k, q in enumerate(list(db < thr_db) + [False]):
        if q and s is None: s = k
        elif not q and s is not None: runs.append((s * hop, k * hop)); s = None
    return runs, n * hop


def tighten(a, max_pause=0.5):
    runs, nn = _runs(a)
    keep = int(max_pause * SR); fade_n = int(SR * 0.01)
    pos, end, out = 0, len(a), []
    for s0, e0 in runs:
        if s0 == 0: pos = max(0, e0 - int(SR * 0.05)); continue
        if e0 >= nn: end = min(len(a), s0 + int(SR * 0.10)); continue
        if e0 - s0 <= keep: continue
        out.append(a[pos: s0 + keep // 2].copy()); pos = e0 - keep // 2
    out.append(a[pos:end].copy())
    for seg in out[1:]: seg[:fade_n] *= np.linspace(0, 1, min(fade_n, len(seg)))
    for seg in out[:-1]: seg[-fade_n:] *= np.linspace(1, 0, min(fade_n, len(seg)))
    return np.concatenate(out)


def trim_lead(a, thr_db=-30, pre=0.08):
    """Drop quiet breaths before the first clearly voiced frame (keeps captions/mouths in sync)."""
    hop = SR // 100; n = len(a) // hop
    db = 20 * np.log10(np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
    loud = np.nonzero(db > thr_db)[0]
    if not len(loud): return a
    i = max(0, loud[0] * hop - int(SR * pre))
    out = a[i:].copy(); f = min(int(SR * 0.01), len(out)); out[:f] *= np.linspace(0, 1, f)
    return out


clips = {l["id"]: trim_lead(tighten(read_wav(f"{ROOT}/clips/{l['id']}.wav"))) for l in lines}


def envelope(a):
    hop = SR // FPS; n = len(a) // hop + 1
    a = np.pad(a, (0, n * hop - len(a)))
    e = np.sqrt((a.reshape(n, hop) ** 2).mean(1))
    return np.clip(e / (np.percentile(e, 95) + 1e-6), 0, 1)


envs = {k: envelope(v) for k, v in clips.items()}

# ------------------------------------------------------------------ timeline
GAP, SEC_LEAD = 0.3, 0.45
sections, order = {}, []
t, prev = 0.15, None
for l in lines:
    if l["sec"] != prev:
        if prev is not None: t += 0.25 + (0.45 if prev.startswith("ROUND") else 0.0)
        sections[l["sec"]] = {"start": t, "lines": []}; order.append(l["sec"])
        t += SEC_LEAD if prev is not None else 0.0
        prev = l["sec"]
    sec = sections[l["sec"]]
    st = sec["lines"][-1]["start"] if l.get("with_prev") else t
    d = len(clips[l["id"]]) / SR
    sec["lines"].append(dict(id=l["id"], spk=l["spk"], text=l["text"], start=st, dur=d, with_prev=l.get("with_prev", False)))
    t = max(t, st + d + GAP) + l.get("pause_after", 0)
TOTAL = t + 2.6
for i, n in enumerate(order):
    sections[n]["end"] = sections[order[i + 1]]["start"] if i + 1 < len(order) else TOTAL
ALL = [x for n in order for x in sections[n]["lines"]]


class Sec:
    def __init__(self, name, T):
        s = sections[name]; self.s = s; self.ls = s["lines"]; self.t = T - s["start"]; self.T = T

    def L(self, k): return self.ls[k]["start"] - self.s["start"]
    def E(self, k): return self.L(k) + self.ls[k]["dur"]
    def on(self, k): return self.L(k) <= self.t < self.E(k)
    def at(self, k, f=0.0): return self.L(k) + self.ls[k]["dur"] * f


def talk(spk, T):
    for x in ALL:
        if x["spk"] == spk and x["start"] <= T < x["start"] + x["dur"]:
            e = envs[x["id"]]; return float(e[min(int((T - x["start"]) * FPS), len(e) - 1)])
    return 0.0




# EP3 cast + scenes (spliced into render.py by build_render.py)
# ------------------------------------------------------------------ cast
PX, NX, FY = 250, 800, 1180
RIZ_BODY = INK
BONI_BODY = (0.62, 0.1, 0.12)


def PAT(c, S, expr="smile", pose="idle", x=PX, y=FY, s=1.0, **kw):
    return figure(c, x, y, s, BLUE, "pat", expr, pose, talk=talk("PAT", S.T), t=S.T, facing=1, **kw)


def NASH(c, S, expr="smug", pose="idle", x=NX, y=FY, s=1.0, **kw):
    return figure(c, x, y, s, RED, "nash", expr, pose, talk=talk("NASH", S.T), t=S.T + 1.3, facing=-1, **kw)


def RIZAL(c, S, x, y, s=1.0, pose="hold", expr="smile", alpha=1.0, prop="book"):
    return figure(c, x, y, s, RIZ_BODY, "rizal", expr, pose, t=S.T, facing=1, alpha=alpha, prop=prop, bob=False)


def BONI(c, S, x, y, s=1.0, pose="fist", expr="happy", alpha=1.0, prop="bolo"):
    return figure(c, x, y, s, BONI_BODY, "boni", expr, pose, t=S.T + 0.7, facing=-1, alpha=alpha, prop=prop, bob=False)


def header(c, S, label, sub=None):
    round_box(c, label, 540, 300, appear(S.t, 0.1), size=84)
    if sub: text(c, sub, 540, 420, HAND, 52, INK, bold=True, alpha=fade(S.t, 0.35))
    n = int(label.split()[-1]) if label.split()[-1].isdigit() else 0
    if n:  # 1/3 2/3 3/3 progress so viewers know how much is left
        text(c, f"{n}/3", 900, 230, MARKER, 48, GREY)
        for i in range(3):
            c.arc(860 + i * 40, 262, 12, 0, 2 * math.pi)
            c.set_source_rgb(*(YELLOW if i < n else (0.82, 0.8, 0.76))); c.fill_preserve()
            c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()


def note(c, s, x, y, p, col=INK, size=44, w=420, fill=WHITE, stroke=INK, rot=0.0):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p); c.translate(x, y); c.rotate(rot)
    ls = wrap(c, s, HAND, size, w - 50, True)
    h = len(ls) * size * 1.2 + 40
    card(c, -w / 2, -h / 2, w, h, fill=fill, stroke=stroke, r=20, lw=4, sh=6)
    for i, l in enumerate(ls):
        text(c, l, 0, -h / 2 + 20 + size * 0.95 + i * size * 1.2, HAND, size, col, bold=True)
    c.restore()


def stamp(c, s, x, y, p, col, size=64, rot=-0.12):
    if p <= 0: return
    c.save(); c.translate(x, y); c.rotate(rot); pop_at(c, 0, 0, p)
    font(c, MARKER, size); w = text_w(c, s) + 50
    rrect(c, -w / 2, -size * 0.75, w, size * 1.3, 12); c.set_source_rgb(*col); c.set_line_width(8); c.stroke()
    text(c, s, 0, size * 0.33, MARKER, size, col); c.restore()


def calendar(c, x, y, p):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    card(c, x - 150, y - 140, 300, 280, r=22)
    rrect(c, x - 150, y - 140, 300, 80, 22); c.set_source_rgb(*RED); c.fill()
    c.rectangle(x - 150, y - 90, 300, 30); c.fill()
    text(c, "NOBYEMBRE", x, y - 85, SANS, 34, WHITE, bold=True)
    text(c, "30", x, y + 70, MARKER, 130, INK)
    c.restore()


def book(c, x, y, w, h, col, title, sub=None, rot=0.0, p=1.0):
    if p <= 0: return
    c.save(); c.translate(x, y); c.rotate(rot); pop_at(c, 0, 0, p)
    rrect(c, -w / 2, -h / 2, w, h, 8); c.set_source_rgb(*col); c.fill_preserve()
    c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    c.rectangle(-w / 2 + 10, -h / 2, 10, h); c.set_source_rgba(0, 0, 0, 0.25); c.fill()
    text(c, title, 4, -6, MARKER, 38, YELLOW)
    if sub: text(c, sub, 4, 34, MARKER, 26, YELLOW)
    c.restore()


def kkk_flag(c, x, y, p, t):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    c.set_source_rgb(0.45, 0.3, 0.15); c.set_line_width(7); c.move_to(x - 100, y - 60); c.line_to(x - 100, y + 170); c.stroke()
    c.move_to(x - 100, y - 60)
    for i in range(0, 201, 20): c.line_to(x - 100 + i, y - 60 + math.sin(i / 30 + t * 4) * 6)
    for i in range(200, -1, -20): c.line_to(x - 100 + i, y + 60 + math.sin(i / 30 + t * 4) * 6)
    c.close_path(); c.set_source_rgb(*RED); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    text(c, "K K K", x, y + 22, MARKER, 52, WHITE)
    c.restore()


def candle(c, x, y, t):
    c.save()
    c.rectangle(x - 14, y - 70, 28, 70); c.set_source_rgb(1, 0.97, 0.88); c.fill_preserve()
    c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()
    fl = 1 + math.sin(t * 9) * 0.12
    c.save(); c.translate(x, y - 86); c.scale(1, fl)
    c.move_to(0, -22); c.curve_to(14, -4, 10, 12, 0, 12); c.curve_to(-10, 12, -14, -4, 0, -22)
    c.set_source_rgb(1, 0.7, 0.15); c.fill(); c.restore()
    c.restore()


# ------------------------------------------------------------------ scenes
OLIVE = (0.42, 0.45, 0.2)


def badge(c, S):
    """'ALAM MO BA? #9' series badge shown on every fact scene."""
    rrect(c, 330, 130, 420, 80, 40); c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    text(c, "ALAM MO BA? #9", 540, 186, MARKER, 46, INK)


def fact_header(c, S, n, title):
    badge(c, S)
    round_box(c, f"FACT {n}", 540, 310, appear(S.t, 0.1), size=78)
    text(c, title, 540, 425, HAND, 52, INK, bold=True, alpha=fade(S.t, 0.3))
    for i in range(3):
        c.arc(470 + i * 70, 480, 14, 0, 2 * math.pi)
        c.set_source_rgb(*(YELLOW if i < n else (0.82, 0.8, 0.76))); c.fill_preserve()
        c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()


def countdown(c, S, k):
    """3-2-1 between the end of question line k and the next line."""
    t0 = S.E(k); t1 = S.L(k + 1)
    if not (t0 <= S.t < t1): return
    dur = max(t1 - t0, 0.1)
    i = min(2, int((S.t - t0) / dur * 3))
    num = 3 - i
    tt = (S.t - t0) - i * dur / 3
    p = back_out(clamp(tt / 0.25))
    dim(c, 0.55)
    c.save(); pop_at(c, 540, 820, p)
    c.arc(540, 820, 170, 0, 2 * math.pi); c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(10); c.stroke()
    text(c, str(num), 540, 900, MARKER, 220, INK)
    c.restore()
    text(c, "HULAAN MO MUNA!", 540, 600, MARKER, 70, RED, outline=WHITE, outline_w=8, rot=-0.04)


def verdict(c, S, k, label, col):
    if S.t < S.L(k): return
    stamp(c, label, 540, 560, appear(S.t, S.L(k), 0.3), col, 72, rot=-0.08)


def mystery_boxes(c, S):
    for i in range(3):
        x = 240 + i * 300
        q = appear(S.t, S.at(0, 0.35 + i * 0.12))
        if q <= 0: continue
        c.save(); pop_at(c, x, 700, q)
        rrect(c, x - 110, 590, 220, 220, 24); c.set_source_rgb(*[RED, BLUE, YELLOW][i]); c.fill_preserve()
        c.set_source_rgb(*INK); c.set_line_width(6); c.stroke()
        text(c, "?", x, 760, MARKER, 160, WHITE, outline=INK, outline_w=8)
        c.restore()


def shop(c, x, y, p, sign, sub, col):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    c.move_to(x - 200, y - 120); c.line_to(x + 200, y - 120); c.line_to(x + 170, y - 190); c.line_to(x - 170, y - 190); c.close_path()
    c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    for k in range(5):
        c.rectangle(x - 200 + k * 80, y - 120, 40, 22); c.set_source_rgb(1, 1, 1); c.fill()
    c.rectangle(x - 180, y - 98, 360, 200); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    text(c, sign, x, y - 30, MARKER, 46, col)
    text(c, sub, x, y + 40, HAND, 40, INK, bold=True)
    c.restore()


def cone(c, x, y, s=1.0):
    c.save(); c.translate(x, y); c.scale(s, s)
    c.move_to(-40, 0); c.line_to(0, 110); c.line_to(40, 0); c.close_path()
    c.set_source_rgb(0.85, 0.62, 0.3); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    c.arc(0, -12, 44, 0, 2 * math.pi); c.set_source_rgb(1, 0.75, 0.8); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    c.restore()


def burger(c, x, y, s=1.0):
    c.save(); c.translate(x, y); c.scale(s, s)
    c.arc(0, 0, 70, math.pi, 2 * math.pi); c.close_path(); c.set_source_rgb(0.85, 0.6, 0.25); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    rrect(c, -75, 4, 150, 18, 8); c.set_source_rgb(0.3, 0.7, 0.3); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    rrect(c, -72, 22, 144, 26, 10); c.set_source_rgb(0.45, 0.25, 0.12); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    rrect(c, -70, 48, 140, 26, 12); c.set_source_rgb(0.85, 0.6, 0.25); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    c.restore()


def drumstick(c, x, y, s=1.0):
    c.save(); c.translate(x, y); c.scale(s, s); c.rotate(-0.5)
    c.save(); c.scale(1, 0.75); c.arc(0, 0, 70, 0, 2 * math.pi); c.restore()
    c.set_source_rgb(0.75, 0.42, 0.15); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    c.rectangle(60, -10, 70, 20); c.set_source_rgb(1, 0.97, 0.9); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    c.arc(135, -12, 12, 0, 2 * math.pi); c.arc(135, 12, 12, 0, 2 * math.pi); c.set_source_rgb(1, 0.97, 0.9); c.fill()
    c.restore()


def cup(c, x, y, s=1.0, label=""):
    c.save(); c.translate(x, y); c.scale(s, s)
    c.move_to(-60, -80); c.line_to(60, -80); c.line_to(45, 90); c.line_to(-45, 90); c.close_path()
    c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    rrect(c, -70, -110, 140, 32, 10); c.set_source_rgb(0.35, 0.22, 0.12); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    c.rectangle(-52, -20, 104, 50); c.set_source_rgb(0.55, 0.35, 0.2); c.fill()
    for k in range(3):
        c.move_to(-20 + k * 20, -125); c.curve_to(-30 + k * 20, -145, -10 + k * 20, -160, -20 + k * 20, -180)
    c.set_source_rgba(0.5, 0.5, 0.5, 0.6); c.set_line_width(4); c.stroke()
    c.restore()
    if label: pill(c, label, x, y + 130 * s, INK, 26)


def scene_hook(c, S):
    # 0 N "Alam mo ba? ... Hulaan mo kung alin ang totoo."  1 NASH "Easy!"  2 PAT "Game!"
    text(c, "ALAM MO BA?", 540, 330, MARKER, 130, YELLOW, outline=INK, outline_w=14,
         scale=max(appear(S.t, 0.0, 0.25), 0.7 if S.t < 0.05 else 0), rot=-0.03)
    text(c, "Pinoy brands edition", 540, 450, HAND, 58, INK, bold=True, alpha=max(fade(S.t, 0.25), 0.0))
    mystery_boxes(c, S)
    PAT(c, S, "happy" if S.t >= S.L(2) else "smile", "wave" if S.on(2) else "idle", x=250, y=1220, s=0.95)
    NASH(c, S, "smug", "hips" if S.t >= S.L(1) else "idle", x=830, y=1220, s=0.95)
    if S.t >= S.L(1): text(c, "EASY!", 830, 880, MARKER, 70, RED, outline=WHITE, outline_w=8, rot=0.06, scale=appear(S.t, S.L(1)))


def scene_f1(c, S):
    # 0 N question  [countdown]  1 NASH guess  2 N reveal  3 NASH reaction
    fact_header(c, S, 1, "Jollibee: ice cream muna?")
    reveal = S.t >= S.L(2)
    if not reveal:
        cone(c, 380, 720, 1.1); text(c, "o", 540, 760, MARKER, 70, INK); burger(c, 700, 740, 1.1)
    else:
        shop(c, 540, 860, appear(S.t, S.at(2, 0.05)), "ICE CREAM", "Cubao, 1975", (1, 0.6, 0.7))
        if S.t >= S.at(2, 0.5):
            burger(c, 540, 1060, 0.6 * appear(S.t, S.at(2, 0.5)))
            text(c, "1978: BURGERS!", 540, 1180, MARKER, 52, RED, scale=appear(S.t, S.at(2, 0.72)))
    verdict(c, S, 2, "TOTOO!", GREEN)
    ne, np_ = "smug", "idle"
    if S.t >= S.L(1): ne, np_ = "smug", "point"
    if S.t >= S.L(3): ne, np_ = "shock", "shrug"
    NASH(c, S, ne, np_, x=870, y=1300, s=0.75)
    PAT(c, S, "smile", "idle", x=210, y=1300, s=0.75)
    if S.on(1): speech_bubble(c, "Burger agad 'yan!", 760, 880, 360, 40, tail=(0.3, 1), p=appear(S.t, S.L(1)))
    countdown(c, S, 0)


def scene_f2(c, S):
    # 0 N question  [countdown]  1 PAT guess  2 N reveal
    fact_header(c, S, 2, "Max's: para sa mga sundalo?")
    reveal = S.t >= S.L(2)
    if not reveal:
        drumstick(c, 470, 760, 1.2)
        for i in range(2): mini(c, 760 + i * 110, 900, 0.5, body=OLIVE, expr="smile", pose="idle", t=S.T)
        text(c, "?", 820, 640, MARKER, 110, INK)
    else:
        shop(c, 540, 840, appear(S.t, S.at(2, 0.05)), "CAFÉ", "1945", (0.85, 0.4, 0.2))
        for i in range(3):
            mini(c, 360 + i * 180, 1110, 0.5, body=OLIVE, expr="happy", pose="wave" if i == 1 else "idle", t=S.T + i,
                 alpha=fade(S.t, S.at(2, 0.25 + i * 0.05)))
        if S.t >= S.at(2, 0.7):
            drumstick(c, 800, 620, 0.7 * appear(S.t, S.at(2, 0.7)))
            pill(c, "recipe ni Ruby", 800, 700, RED, 30, alpha=fade(S.t, S.at(2, 0.75)))
    verdict(c, S, 2, "TOTOO!", GREEN)
    PAT(c, S, "smile", "think" if S.t >= S.L(1) else "idle", x=210, y=1300, s=0.75)
    NASH(c, S, "smug", "idle", x=870, y=1300, s=0.75)
    if S.on(1): speech_bubble(c, "Parang totoo?", 300, 880, 320, 40, tail=(-0.3, 1), p=appear(S.t, S.L(1)))
    countdown(c, S, 0)


def scene_f3(c, S):
    # 0 N question  [countdown]  1 NASH "ATIN 'YAN!"  2 N twist  3 NASH "Sabi ko sa'yo"
    fact_header(c, S, 3, "Coffee Bean: atin na?")
    reveal = S.t >= S.L(2)
    if not reveal:
        cup(c, 540, 780, 1.2)
    else:
        cup(c, 330, 800, 0.9, "USA, 1963")
        if S.t >= S.at(2, 0.45):
            text(c, ">", 540, 820, MARKER, 110, INK, scale=appear(S.t, S.at(2, 0.45)))
            q = appear(S.t, S.at(2, 0.5))
            c.save(); pop_at(c, 760, 780, q)
            card(c, 620, 680, 280, 200, r=20)
            text(c, "2019", 760, 760, MARKER, 70, RED)
            text(c, "Jollibee group", 760, 830, HAND, 38, INK, bold=True)
            c.restore()
        if S.t >= S.at(2, 0.8):
            text(c, "MEDYO ATIN NA!", 540, 1010, MARKER, 60, YELLOW, outline=INK, outline_w=10, rot=-0.04, scale=appear(S.t, S.at(2, 0.8)))
    verdict(c, S, 2, "MAY TWIST!", (0.9, 0.55, 0.05))
    ne, np_ = "smug", "idle"
    if S.t >= S.L(1): ne, np_ = "happy", "fist"
    if S.t >= S.L(3): ne, np_ = "happy", "cheer"
    NASH(c, S, ne, np_, x=870, y=1300, s=0.75)
    PAT(c, S, "smile", "idle", x=210, y=1300, s=0.75)
    if S.on(1): speech_bubble(c, "ATIN 'YAN!", 760, 880, 300, 46, tail=(0.3, 1), p=appear(S.t, S.L(1)), family=MARKER, color=RED)
    countdown(c, S, 0)


def scene_ending(c, S):
    # 0 PAT "Kita mo? Ang galing ng Pinoy..."  1 N CTA
    badge(c, S)
    if S.t < S.L(1):
        PAT(c, S, "happy", "wave", x=540, y=1240, s=1.1)
        cone(c, 250, 700, 0.8); text(c, ">", 420, 730, MARKER, 90, INK)
        c.save(); c.arc(700, 700, 120, 0, 2 * math.pi); c.set_source_rgb(0.55, 0.78, 0.95); c.fill_preserve()
        c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
        c.move_to(600, 660); c.curve_to(650, 600, 720, 640, 760, 620); c.curve_to(800, 680, 720, 720, 640, 740); c.close_path()
        c.set_source_rgb(0.35, 0.7, 0.35); c.fill(); c.restore()
        text(c, "Pinoy, hanggang buong mundo!", 540, 420, MARKER, 56, BLUE, scale=appear(S.t, S.at(0, 0.5)))
        return
    PAT(c, S, "happy", "cheer", x=250, y=1240)
    NASH(c, S, "happy", "cheer", x=830, y=1240)
    text(c, "ILAN ANG TAMA MO?", 540, 380, MARKER, 80, INK, scale=appear(S.t, S.L(1)))
    text(c, "__ / 3", 540, 540, MARKER, 150, YELLOW, outline=INK, outline_w=12, scale=appear(S.t, S.L(1) + 0.2))
    text(c, "Comment mo!", 540, 700, HAND, 66, INK, bold=True, scale=appear(S.t, S.at(1, 0.45)))
    pill(c, "May 'Alam mo ba?' ka? Baka ikaw ang next!", 540, 800, BLUE, 30, alpha=fade(S.t, S.at(1, 0.6)))
    confetti(c, S.t, S.at(1, 0.3), seed=13, n=55)


SCENES = {"HOOK": scene_hook, "FACT 1": scene_f1, "FACT 2": scene_f2, "FACT 3": scene_f3, "ENDING": scene_ending}


def scene_fn(name):
    for k, f in SCENES.items():
        if name.startswith(k): return f
    raise KeyError(name)


# ------------------------------------------------------------------ captions
def chunks_for(x):
    txt = re.sub(r"\[[^\]]*\]", "", x["text"]).replace("  ", " ").strip()
    words, out, cur = txt.split(), [], []
    for w in words:
        cur.append(w)
        if len(cur) >= 5 or (re.search(r"[.!?:]$", w) and len(cur) >= 2) or (w.endswith(",") and len(cur) >= 3):
            out.append(" ".join(cur)); cur = []
    if cur:
        if out and len(cur) <= 1: out[-1] += " " + cur[0]
        else: out.append(" ".join(cur))
    tot = sum(len(o) for o in out); acc = 0; res = []
    for o in out:
        s = x["start"] + x["dur"] * acc / tot; acc += len(o)
        res.append((s, x["start"] + x["dur"] * acc / tot, o))
    return res


CAPS = []
for i, x in enumerate(ALL):
    if x.get("with_prev"): continue
    both = i + 1 < len(ALL) and ALL[i + 1].get("with_prev")
    for s, e, o in chunks_for(x):
        CAPS.append((s, e, o, "PAT & NASH" if both else x["spk"]))


def draw_caption(c, T):
    for s, e, ch, spk in CAPS:
        if s <= T < e + 0.12:
            y = 1420
            size = 60
            font(c, SANS, size, bold=True)
            while text_w(c, ch) > 900 and size > 40:
                size -= 2; font(c, SANS, size, bold=True)
            words = ch.split(); sp = text_w(c, " ")
            ws = [text_w(c, w) for w in words]
            tot = sum(ws) + sp * (len(words) - 1)
            rrect(c, 540 - tot / 2 - 26, y - size - 6, tot + 52, size + 36, 18); c.set_source_rgba(*PAPER, 0.9); c.fill()
            # current word by character position
            frac = clamp((T - s) / max(e - s, 1e-3))
            cum, cur = 0, len(words) - 1
            nchar = sum(len(w) for w in words)
            for i, w in enumerate(words):
                cum += len(w)
                if cum / nchar >= frac: cur = i; break
            x = 540 - tot / 2
            for i, (w, wd) in enumerate(zip(words, ws)):
                if i == cur:
                    rrect(c, x - 8, y - size + 2, wd + 16, size + 16, 10); c.set_source_rgb(*YELLOW); c.fill()
                text(c, w, x, y, SANS, size, INK, align="left", bold=True)
                x += wd + sp
            if spk != "NARRATOR":
                col = {"PAT": BLUE, "NASH": RED}.get(spk, (0.45, 0.2, 0.6))
                pill(c, spk, 540, y - size - 38, col, 30)
            return


# ------------------------------------------------------------------ frame
TRANS = 0.35


def section_at(T):
    cur = order[0]
    for n in order:
        if sections[n]["start"] <= T: cur = n
    return cur


def draw_frame(c, T):
    E.paint_bg(c)
    name = section_at(T); i = order.index(name); st = sections[name]["start"]
    if i > 0 and T < st + TRANS:
        e = ease_in_out((T - st) / TRANS); pn = order[i - 1]
        c.save(); c.translate(-W * e, 0); scene_fn(pn)(c, Sec(pn, T)); c.restore()
        c.save(); c.translate(W * (1 - e), 0); scene_fn(name)(c, Sec(name, T)); c.restore()
    else:
        scene_fn(name)(c, Sec(name, T))
    draw_caption(c, T)


# ------------------------------------------------------------------ audio mix
def sfx_pop(n=0.09):
    tt = np.arange(int(SR * n)) / SR
    return (np.sin(2 * np.pi * (500 + 900 * tt / n) * tt) * np.exp(-tt * 40) * 0.35).astype(np.float32)


def sfx_whoosh():
    rnd = np.random.default_rng(1); n = int(SR * 0.3); tt = np.arange(n) / SR
    lp = np.convolve(rnd.standard_normal(n), np.ones(30) / 30, "same")
    return (lp * np.sin(np.pi * tt / tt[-1]) ** 2 * 0.25).astype(np.float32)


def sfx_ding():
    tt = np.arange(int(SR * 0.6)) / SR
    return ((np.sin(2 * np.pi * 1318 * tt) + 0.5 * np.sin(2 * np.pi * 1976 * tt)) * np.exp(-tt * 6) * 0.2).astype(np.float32)


def build_audio(path):
    n = int((TOTAL + 0.5) * SR)
    vo = np.zeros(n, np.float32); fx = np.zeros(n, np.float32)

    def add(buf, a, t):
        i = int(t * SR); j = min(n, i + len(a)); buf[i:j] += a[: j - i]

    for x in ALL: add(vo, clips[x["id"]], x["start"])
    for k, name in enumerate(order):
        st = sections[name]["start"]
        if k: add(fx, sfx_whoosh(), st)
        if name.startswith("ROUND"): add(fx, sfx_pop(), st + 0.1)
    music = np.zeros(n, np.float32)
    mpath = os.path.join(ROOT, "..", "youtube-patriot", "audio", "music_little_grin.mp3")
    if os.path.exists(mpath):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mpath, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                             capture_output=True, check=True).stdout
        m = np.frombuffer(raw, np.int16).astype(np.float32)[: int(SR * 109)] / 32768
        music[: min(n, len(m))] = m[: min(n, len(m))]
        win = int(SR * 0.25)
        env = np.sqrt(np.convolve(vo ** 2, np.ones(win) / win, "same"))
        speech = np.convolve(np.clip(env * 12, 0, 1), np.ones(int(SR * 0.4)) / int(SR * 0.4), "same")
        music *= (0.34 - 0.20 * speech) * np.clip(np.arange(n) / (SR * 0.3), 0, 1) * np.clip((n - np.arange(n)) / (SR * 2), 0, 1)
    for x in ALL:
        pa = [l for l in lines if l["id"] == x["id"]][0].get("pause_after", 0)
        if pa:
            t0 = x["start"] + x["dur"] + GAP
            for i in range(3):
                tt = np.arange(int(SR * 0.08)) / SR
                add(fx, (np.sin(2 * np.pi * 1000 * tt) * np.exp(-tt * 50) * 0.4).astype(np.float32), t0 + i * pa / 3)
            add(fx, sfx_ding(), x["start"] + x["dur"] + GAP + pa)
    mix = vo + fx * 0.8 + music
    mix *= min(1.0, 0.98 / (np.abs(mix).max() + 1e-9))
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


# ------------------------------------------------------------------ main
def render_range(f0, f1, out):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                          "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        c.save(); draw_frame(c, f / FPS); c.restore(); surf.flush(); p.stdin.write(surf.get_data())
    p.stdin.close(); p.wait()


if __name__ == "__main__":
    mode = sys.argv[1]
    print(f"total {TOTAL:.1f}s")
    if mode == "timeline":
        for n in order: print(f"{sections[n]['start']:6.2f}-{sections[n]['end']:6.2f} {n}")
    elif mode == "preview":
        os.makedirs(f"{ROOT}/preview", exist_ok=True)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        for a in sys.argv[2:]:
            c = cairo.Context(surf); draw_frame(c, float(a)); surf.write_to_png(f"{ROOT}/preview/t{float(a):06.2f}.png")
    elif mode == "check":
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); bad = 0
        for T in np.arange(0, TOTAL, 1 / 10):
            try: c = cairo.Context(surf); draw_frame(c, T)
            except Exception as e:
                bad += 1
                if bad < 5: print("ERR", round(T, 2), section_at(T), repr(e))
        print("errors:", bad)
    elif mode == "video":
        from multiprocessing import Process
        nw = int(sys.argv[2]) if len(sys.argv) > 2 else 4
        os.makedirs(f"{ROOT}/out/parts", exist_ok=True)
        nf = int(TOTAL * FPS); edges = [nf * i // nw for i in range(nw + 1)]
        ps = [Process(target=render_range, args=(edges[i], edges[i + 1], f"{ROOT}/out/parts/p{i}.mp4")) for i in range(nw)]
        [p.start() for p in ps]; [p.join() for p in ps]
        build_audio(f"{ROOT}/out/mix.wav")
        with open(f"{ROOT}/out/parts/list.txt", "w") as fh:
            for i in range(nw): fh.write(f"file 'p{i}.mp4'\n")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{ROOT}/out/parts/list.txt",
                        "-i", f"{ROOT}/out/mix.wav", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                        f"{ROOT}/out/ep5_alam_mo_ba_9_tiktok.mp4"], check=True)
        print("done")
