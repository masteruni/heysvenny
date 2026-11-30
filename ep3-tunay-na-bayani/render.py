"""EP3 '2 Pinoy. 1 Bayani?' TikTok renderer (1080x1920), same doodle style as EP1.

usage: python3 render.py timeline | preview <secs...> | check | video [workers]
"""
import json, math, os, re, subprocess, sys, wave, random
import numpy as np
import cairo

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "..", "youtube-patriot"))
import engine as E
from engine import (INK, BLUE, RED, YELLOW, GREEN, GREY, WHITE, PAPER, MARKER, HAND, SANS, text, ctext, card, rrect,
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
    t = max(t, st + d + GAP)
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
def scene_hook(c, S):
    # 0 N "Dalawang bayani... Hulaan mo"  1 N "Meet Team Rizal... at Team Bonifacio"  2 PAT  3 NASH
    text(c, "2 BAYANI.", 540, 300, MARKER, 120, INK, scale=max(appear(S.t, 0.0, 0.25), 0.7 if S.t < 0.05 else 0))
    text(c, "1 NATIONAL HERO?", 540, 430, MARKER, 92, BLUE, scale=max(appear(S.t, 0.1, 0.3), 0.7 if S.t < 0.05 else 0))
    if S.t < S.L(1) + 0.3:
        k = 1 - fade(S.t, S.L(1), 0.4)
        c.save(); c.push_group()
        RIZAL(c, S, 300, 1180, 1.0, pose="hold")
        BONI(c, S, 780, 1180, 1.0, pose="fist")
        text(c, "?", 540, 900, MARKER, 220, YELLOW, outline=INK, outline_w=12, scale=appear(S.t, S.at(0, 0.6)))
        card(c, 165, 1200, 270, 60, r=12, lw=4, sh=4); text(c, "José Rizal", 300, 1242, HAND, 38, INK, bold=True)
        card(c, 630, 1200, 300, 60, r=12, lw=4, sh=4); text(c, "Andrés Bonifacio", 780, 1242, HAND, 36, INK, bold=True)
        c.pop_group_to_source(); c.paint_with_alpha(k); c.restore()
    if S.t >= S.L(1):
        a = fade(S.t, S.L(1) + 0.1)
        pe, pp, prop = ("happy", "hold", "book") if S.t >= S.L(2) else ("smile", "wave", None)
        PAT(c, S, pe, pp, prop=prop, alpha=a)
        ne, np_ = ("smug", "fist") if S.t >= S.L(3) else ("smug", "hips")
        NASH(c, S, ne, np_, crown=S.t >= S.at(3, 0.75), alpha=fade(S.t, S.at(1, 0.5)))
        pill(c, "TEAM RIZAL", PX, 1250, BLUE, 36, alpha=fade(S.t, S.at(1, 0.2)))
        pill(c, "TEAM BONIFACIO", NX, 1250, RED, 36, alpha=fade(S.t, S.at(1, 0.6)))
    if S.t >= S.L(2):
        heart(c, PX + 10, 700, 36, BLUE, fill=True)
        text(c, "PLUMA", PX, 640, MARKER, 52, BLUE, scale=appear(S.t, S.at(2, 0.4)))
    if S.t >= S.L(3):
        text(c, "LABAN!", NX, 660, MARKER, 66, RED, rot=0.06, scale=appear(S.t, S.at(3, 0.3)))


def scene_r1(c, S):
    # 0 N "Round one. Ang sandata."  1 PAT Noli/Fili  2 NASH Katipunan 1892
    header(c, S, "ROUND 1", "Ang sandata")
    PAT(c, S, "happy" if S.t >= S.L(1) else "smile", "hold" if S.t >= S.L(1) else "idle", prop="book" if S.t >= S.L(1) else None)
    NASH(c, S, "happy" if S.t >= S.L(2) else "smug", "fist" if S.t >= S.L(2) else "idle")
    book(c, 190, 620, 150, 200, (0.55, 0.12, 0.12), "NOLI", None, rot=-0.08, p=appear(S.t, S.at(1, 0.1)))
    book(c, 340, 640, 150, 200, (0.15, 0.25, 0.5), "EL", "FILI", rot=0.06, p=appear(S.t, S.at(1, 0.4)))
    if S.t >= S.at(1, 0.7): pill(c, "2 LIBRO", 265, 770, BLUE, 34, alpha=fade(S.t, S.at(1, 0.7)))
    kkk_flag(c, 830, 600, appear(S.t, S.at(2, 0.05)), S.T)
    text(c, "1892", 650, 560, MARKER, 70, RED, scale=appear(S.t, S.at(2, 0.3)), rot=-0.08)
    if S.t >= S.at(2, 0.6): pill(c, "LABAN!", 800, 770, RED, 34, alpha=fade(S.t, S.at(2, 0.6)))


def scene_r2(c, S):
    # 0 N "Round two. Ang sakripisyo."  1 N facts  2 NASH "Ang sakit naman nun."
    header(c, S, "ROUND 2", "Ang sakripisyo")
    dim(c, 0.18, (0.6, 0.6, 0.65))
    for i, (name, date, by, x, t0) in enumerate([("JOSÉ RIZAL", "Dis 30, 1896", "sa utos ng mga Espanyol", 290, S.at(1, 0.02)),
                                                 ("ANDRÉS BONIFACIO", "Mayo 10, 1897", "sa utos ng kapwa rebolusyonaryo", 790, S.at(1, 0.48))]):
        p = appear(S.t, t0)
        if p <= 0: continue
        c.save(); pop_at(c, x, 660, p)
        card(c, x - 225, 500, 450, 330, fill=(0.96, 0.95, 0.92), r=24)
        text(c, name, x, 575, MARKER, 44 if i == 0 else 38, INK)
        text(c, date, x, 650, MARKER, 52, RED if i else BLUE)
        for j, l in enumerate(wrap(c, by, HAND, 38, 380, True)): text(c, l, x, 720 + j * 46, HAND, 38, (0.35, 0.35, 0.35), bold=True)
        candle(c, x - 150, 815, S.T + i); candle(c, x + 150, 815, S.T + i + 1)
        c.restore()
    sad = S.t >= S.at(1, 0.2)
    PAT(c, S, "sad" if sad else "smile", "sad" if sad else "idle", x=330, y=1200, s=0.9)
    NASH(c, S, "sad" if sad else "smug", "sad" if sad else "idle", x=750, y=1200, s=0.9)


def scene_r3(c, S):
    # 0 N "Round three. Ang twist."  1 N "Alam mo ba? Walang batas..."  2/3 PAT+NASH "Ha?!"  4 N Constantino  5 PAT "pareho pala silang bayani?"
    header(c, S, "ROUND 3", "Ang twist")
    if S.t < S.L(4):
        if S.t >= S.L(1):
            q = appear(S.t, S.at(1, 0.15))
            c.save(); pop_at(c, 540, 620, q)
            card(c, 330, 520, 420, 200, fill=(1, 0.98, 0.9), r=16)
            text(c, "BATAS:", 540, 590, MARKER, 50, INK); text(c, "Official National Hero", 540, 660, HAND, 40, INK, bold=True)
            c.restore()
            if S.t >= S.at(1, 0.55): cross(c, 540, 620, 110 * appear(S.t, S.at(1, 0.55)), RED, 14)
            if S.t >= S.at(1, 0.75): text(c, "WALA!", 540, 830, MARKER, 110, RED, outline=WHITE, outline_w=10, scale=appear(S.t, S.at(1, 0.75)))
        shock = S.t >= S.L(2)
        PAT(c, S, "shock" if shock else "smile", "shrug" if shock else "idle")
        NASH(c, S, "shock" if shock else "smug", "shrug" if shock else "idle")
        if shock: text(c, "HA?!", 540, 1040, MARKER, 130, YELLOW, outline=INK, outline_w=12, scale=appear(S.t, S.L(2)))
        return
    if S.t < S.L(5):
        text(c, "BAKIT MAS SIKAT SI RIZAL?", 540, 520, MARKER, 60, INK, scale=appear(S.t, S.L(4)))
        q = appear(S.t, S.at(4, 0.1))
        c.save(); pop_at(c, 540, 690, q)
        book(c, 330, 700, 170, 220, (0.85, 0.75, 0.5), "", None, rot=-0.05)
        text(c, "Veneration", 330, 670, HAND, 30, INK, bold=True); text(c, "Without", 330, 705, HAND, 30, INK, bold=True)
        text(c, "Understanding", 330, 740, HAND, 26, INK, bold=True)
        text(c, "Renato Constantino", 680, 650, MARKER, 40, INK); text(c, "historian", 680, 700, HAND, 40, GREY, bold=True)
        c.restore()
        if S.t >= S.at(4, 0.45):
            pill(c, "REPORMA", 360, 900, BLUE, 40, alpha=fade(S.t, S.at(4, 0.45)))
            text(c, ">", 540, 915, MARKER, 70, INK, alpha=fade(S.t, S.at(4, 0.5)))
            pill(c, "REBOLUSYON", 720, 900, RED, 40, alpha=fade(S.t, S.at(4, 0.55)))
            text(c, "(ayon sa mga Amerikano, sabi ni Constantino)", 540, 990, HAND, 34, GREY, bold=True, alpha=fade(S.t, S.at(4, 0.55)))
        if S.t >= S.at(4, 0.82): stamp(c, "PINAGTATALUNAN PA", 540, 1130, appear(S.t, S.at(4, 0.82)), GREY, 52, rot=-0.06)
        return
    # Pat: "Hmm... so pareho pala silang bayani?"
    PAT(c, S, "smile", "think", x=540, y=1200)
    for x, who, t0 in [(230, "rizal", S.at(5, 0.3)), (850, "boni", S.at(5, 0.45))]:
        a = fade(S.t, t0)
        if who == "rizal": RIZAL(c, S, x, 1180, 0.8, pose="idle", alpha=a, prop=None)
        else: BONI(c, S, x, 1180, 0.8, pose="idle", alpha=a, prop=None)
        if a > 0:
            q = appear(S.t, t0 + 0.2)
            c.save(); pop_at(c, x, 720, q)
            c.arc(x, 720, 66, 0, 2 * math.pi); c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
            text(c, "BAYANI", x, 733, MARKER, 32, INK)
            c.move_to(x - 38, 654); c.line_to(x - 18, 606); c.line_to(x + 18, 606); c.line_to(x + 38, 654)
            c.set_source_rgb(*BLUE); c.set_line_width(10); c.stroke(); c.restore()
    text(c, "PAREHONG BAYANI?", 540, 540, MARKER, 70, INK, scale=appear(S.t, S.at(5, 0.5)))


def scene_lesson(c, S):
    # 0 N "So, ano ang pinagkaiba? ... Kailangan natin ang dalawa."  1 NASH "Ahh... nang hindi minamaliit si Rizal."
    if S.t < S.at(0, 0.18):
        text(c, "ANO ANG", 540, 700, MARKER, 110, INK, scale=appear(S.t, 0.05))
        text(c, "PINAGKAIBA?", 540, 850, MARKER, 130, YELLOW, outline=INK, outline_w=12, scale=appear(S.t, 0.25), rot=-0.02)
        return
    if S.t < S.L(1):
        RIZAL(c, S, 270, 1180, 1.0, pose="point", prop=None)
        BONI(c, S, 810, 1180, 1.0, pose="fist")
        q1 = appear(S.t, S.at(0, 0.25))
        c.save(); pop_at(c, 270, 600, q1)
        c.arc(270, 600, 60, 0, 2 * math.pi); c.set_source_rgb(1, 0.92, 0.4); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
        c.rectangle(245, 660, 50, 36); c.set_source_rgb(0.6, 0.6, 0.6); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
        for k in range(5):
            ang = -math.pi / 2 + (k - 2) * 0.5
            c.move_to(270 + math.cos(ang) * 78, 600 + math.sin(ang) * 78); c.line_to(270 + math.cos(ang) * 105, 600 + math.sin(ang) * 105)
        c.set_line_width(6); c.stroke(); c.restore()
        pill(c, "NAGMULAT NG ISIP", 270, 760, BLUE, 34, alpha=fade(S.t, S.at(0, 0.3)))
        if S.t >= S.at(0, 0.55): text(c, "!", 810, 650, MARKER, 150, RED, scale=appear(S.t, S.at(0, 0.55)))
        pill(c, "NAGPAKILOS NG BAYAN", 810, 760, RED, 32, alpha=fade(S.t, S.at(0, 0.55)))
        if S.t >= S.at(0, 0.8):
            heart(c, 540, 930, 60, RED, fill=True)
            text(c, "Kailangan natin", 540, 400, MARKER, 66, INK, scale=appear(S.t, S.at(0, 0.8)))
            text(c, "ang dalawa.", 540, 485, MARKER, 66, INK, scale=appear(S.t, S.at(0, 0.84)))
        return
    NASH(c, S, "happy", "cheer" if S.t >= S.at(1, 0.6) else "idle", x=540, y=1200, s=1.1)
    for i in range(5):
        t0 = S.at(1, 0.55 + i * 0.07)
        if S.t > t0: heart(c, 380 + i * 80, 760 - (S.t - t0) * 40, 28, RED, fill=True)
    text(c, "Proud sa bayani mo,", 540, 420, MARKER, 58, BLUE, scale=appear(S.t, S.at(1, 0.45)))
    text(c, "nang hindi nangmamaliit.", 540, 500, MARKER, 52, BLUE, scale=appear(S.t, S.at(1, 0.55)))


def scene_ending(c, S):
    # 0 N "Kasi ang pagiging bayani, hindi lang binabasa sa libro..."  1/2 PAT+NASH "Ginagawa!"  3 N CTA
    tt = S.t
    if tt < S.L(3):
        PAT(c, S, "happy" if tt >= S.L(1) else "smile", "flag", x=420, y=1180, prop="flag")
        NASH(c, S, "happy" if tt >= S.L(1) else "smile", "flagL", x=660, y=1180)
        if tt < S.L(1):
            text(c, "Ang pagiging bayani,", 540, 420, HAND, 60, INK, bold=True, alpha=fade(tt, S.at(0, 0.05)))
            text(c, "hindi lang binabasa sa libro...", 540, 500, HAND, 54, INK, bold=True, alpha=fade(tt, S.at(0, 0.5)))
        else:
            banner(c, "GINAGAWA!", 540, 450, appear(tt, S.L(1)), RED, BLUE, 120)
            confetti(c, tt, S.L(1), seed=9, n=70)
        return
    confetti(c, tt, S.L(1), seed=9, n=70)
    PAT(c, S, "happy", "cheer", x=300, y=1180)
    NASH(c, S, "happy", "cheer", x=780, y=1180)
    ctext(c, [("TEAM RIZAL", BLUE), (" o ", INK)], 540, 330, MARKER, 80, scale=appear(tt, S.L(3)))
    text(c, "TEAM BONIFACIO?", 540, 440, MARKER, 84, RED, scale=appear(tt, S.L(3) + 0.2))
    tb = S.at(3, 0.35)
    if tt >= tb:
        for i, (lab, col, x) in enumerate([("RIZAL", BLUE, 300), ("BONIFACIO", RED, 780)]):
            q = appear(tt, tb + i * 0.2)
            c.save(); pop_at(c, x, 590, q)
            rrect(c, x - 200, 545, 400, 96, 48); c.set_source_rgb(*col); c.fill()
            text(c, lab, x, 610, MARKER, 52, WHITE); c.restore()
        text(c, "Comment mo!", 540, 730, HAND, 62, INK, bold=True, scale=appear(tt, tb + 0.4))
    text(c, "Mabuhay ang mga bayani!", 540, 1300, MARKER, 46, RED, alpha=fade(tt, S.at(3, 0.6)))


SCENES = {"HOOK": scene_hook, "ROUND 1": scene_r1, "ROUND 2": scene_r2, "ROUND 3": scene_r3,
          "LESSON": scene_lesson, "ENDING": scene_ending}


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
                        f"{ROOT}/out/ep3_tunay_na_bayani_tiktok.mp4"], check=True)
        print("done")
