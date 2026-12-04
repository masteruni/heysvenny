"""EP4 'Pinoy Pride o Kapit-Pinoy?' TikTok renderer (1080x1920), same doodle style as EP1.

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
BX, KX, FY = 250, 800, 1180
GREEN_B = (0.13, 0.55, 0.28)
ORANGE = (1.0, 0.55, 0.1)
GOLD = (0.86, 0.68, 0.2)


def BIDA(c, S, expr="smile", pose="idle", x=BX, y=FY, s=1.0, **kw):
    return figure(c, x, y, s, GREEN_B, "kart", expr, pose, talk=talk("BIDA", S.T), t=S.T, facing=1, **kw)


def KAPIT(c, S, expr="smug", pose="idle", x=KX, y=FY, s=1.0, **kw):
    return figure(c, x, y, s, ORANGE, "kapit", expr, pose, talk=talk("KAPIT", S.T), t=S.T + 1.3, facing=-1, **kw)


def STAR(c, S, x, y, s=0.75, pose="wave", expr="happy", alpha=1.0, prop=None):
    return figure(c, x, y, s, GOLD, "star", expr, pose, t=S.T + 0.5, facing=1, bob=False, alpha=alpha, prop=prop)


def header(c, S, label, sub=None):
    round_box(c, label, 540, 300, appear(S.t, 0.1), size=84)
    if sub: text(c, sub, 540, 420, HAND, 52, INK, bold=True, alpha=fade(S.t, 0.35))
    n = int(label.split()[-1]) if label.split()[-1].isdigit() else 0
    if n:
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


def bowl(c, x, y, p, label, col=(0.55, 0.3, 0.12)):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    for k in range(3):
        c.move_to(x - 30 + k * 30, y - 40); c.curve_to(x - 40 + k * 30, y - 60, x - 20 + k * 30, y - 75, x - 30 + k * 30, y - 95)
    c.set_source_rgba(0.5, 0.5, 0.5, 0.6); c.set_line_width(4); c.stroke()
    c.move_to(x - 90, y - 30); c.curve_to(x - 85, y + 50, x + 85, y + 50, x + 90, y - 30); c.close_path()
    c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    c.save(); c.translate(x, y - 30); c.scale(1, 0.25); c.arc(0, 0, 88, 0, 2 * math.pi); c.restore()
    c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    c.restore()
    pill(c, label, x, y + 70, INK, 26, alpha=min(1, p))


def trophy(c, x, y, p):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    c.move_to(x - 45, y - 70); c.line_to(x + 45, y - 70); c.curve_to(x + 45, y, x + 10, y + 10, x + 8, y + 20)
    c.line_to(x - 8, y + 20); c.curve_to(x - 10, y + 10, x - 45, y, x - 45, y - 70); c.close_path()
    c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    c.rectangle(x - 28, y + 20, 56, 20); c.set_source_rgb(0.5, 0.35, 0.15); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    c.restore()


def bookshelf(c, x, y, p):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    c.rectangle(x - 130, y - 150, 260, 300); c.set_source_rgb(0.65, 0.45, 0.25); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    cols = [RED, BLUE, YELLOW, GREEN, (0.6, 0.4, 0.8), ORANGE]
    for row in range(3):
        yy = y - 140 + row * 100
        c.move_to(x - 130, yy + 92); c.line_to(x + 130, yy + 92); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
        for b in range(7):
            c.rectangle(x - 118 + b * 34, yy + 20 + (b % 3) * 6, 26, 72 - (b % 3) * 6)
            c.set_source_rgb(*cols[(b + row) % 6]); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(2); c.stroke()
    c.restore()
    pill(c, "LIBRENG LIBRARY", x, y - 180, GREEN_B, 30, alpha=min(1, p))


# ------------------------------------------------------------------ scenes
def scene_hook(c, S):
    # 0 N adobo  1 N "Meet Bida... at si Kapit"  2 BIDA  3 KAPIT
    text(c, "PINOY PRIDE?", 540, 300, MARKER, 110, YELLOW, outline=INK, outline_w=12,
         scale=max(appear(S.t, 0.0, 0.25), 0.7 if S.t < 0.05 else 0), rot=-0.03)
    text(c, "o KAPIT-PINOY?", 540, 420, MARKER, 74, ORANGE, scale=max(appear(S.t, 0.15, 0.3), 0.7 if S.t < 0.05 else 0))
    if S.t < S.L(1) + 0.3:
        k = 1 - fade(S.t, S.L(1), 0.4)
        c.save(); c.push_group()
        STAR(c, S, 540, 1180, 0.95)
        bowl(c, 300, 760, appear(S.t, S.at(0, 0.15)), "1x ADOBO")
        stamp(c, "PINOY PRIDE?!", 690, 760, appear(S.t, S.at(0, 0.45)), RED, 52, rot=0.12)
        c.pop_group_to_source(); c.paint_with_alpha(k); c.restore()
    if S.t >= S.L(1):
        BIDA(c, S, "happy" if S.t >= S.L(2) else "smile", "wave" if S.on(2) else "idle", alpha=fade(S.t, S.L(1)))
        KAPIT(c, S, "happy" if S.t >= S.L(3) else "smug", "phone" if S.t >= S.L(3) else "idle",
              prop="phone" if S.t >= S.L(3) else None, alpha=fade(S.t, S.at(1, 0.5)))
        pill(c, "BIDA", BX, 1250, GREEN_B, 40, alpha=fade(S.t, S.at(1, 0.2)))
        pill(c, "KAPIT", KX, 1250, ORANGE, 40, alpha=fade(S.t, S.at(1, 0.6)))
    if S.t >= S.L(2):
        heart(c, BX + 10, 720, 34, RED, fill=True)
        text(c, "maliliit na bagay", BX + 20, 660, HAND, 40, GREEN_B, bold=True, alpha=fade(S.t, S.at(2, 0.5)))
    if S.t >= S.L(3):
        text(c, "ATIN 'YAN!", KX - 30, 680, MARKER, 66, ORANGE, outline=WHITE, outline_w=8, rot=0.06, scale=appear(S.t, S.at(3, 0.55)))


def scene_r1(c, S):
    # 0 N award  1 KAPIT spam  2 BIDA OPM
    header(c, S, "ROUND 1", "Ang award")
    STAR(c, S, 540, 1180, 0.8, pose="cheer" if S.t > S.at(0, 0.6) else "wave", alpha=fade(S.t, 0.2))
    trophy(c, 540, 700, appear(S.t, S.at(0, 0.6)))
    if S.t >= S.at(0, 0.3):
        pill(c, "LOLO SA TUHOD: PINOY", 540, 540, (0.4, 0.4, 0.4), 28, alpha=fade(S.t, S.at(0, 0.3)))
    ke, kp, kprop = "smug", "idle", None
    if S.t >= S.L(1): ke, kp, kprop = "happy", "phone", "phone"
    KAPIT(c, S, ke, kp, x=860, s=0.9, prop=kprop)
    if S.t >= S.L(1):
        for i, msg in enumerate(["PINOY PRIDE!", "SHARE NA!", "ATIN 'YAN!", "PINOY PRIDE!!"]):
            t0 = S.at(1, 0.08 + i * 0.18)
            if S.t >= t0:
                pill(c, msg, 860 + (i % 2) * 30 - 15, 780 - (S.t - t0) * 55 - i * 12, ORANGE, 28, alpha=clamp(2.8 - (S.t - t0) * 0.5))
    be, bp = "smile", "idle"
    if S.t >= S.L(2): be, bp = "happy", "clap"
    BIDA(c, S, be, bp, x=210, s=0.9)
    if S.t >= S.at(2, 0.45):
        note(c, "OPM artists natin!", 230, 690, appear(S.t, S.at(2, 0.45)), GREEN_B, 38, 330)
        for i in range(3):
            t0 = S.at(2, 0.5 + i * 0.1)
            if S.t > t0: heart(c, 120 + i * 70, 590 - (S.t - t0) * 30, 22, BLUE, fill=True)


def scene_r2(c, S):
    # 0 N interview quote  1 KAPIT traydor  2 BIDA sinigang
    header(c, S, "ROUND 2", "Ang interview")
    STAR(c, S, 540, 1180, 0.8, pose="shrug", expr="smile", alpha=fade(S.t, 0.2))
    if S.t >= S.at(0, 0.35) and S.t < S.L(2):
        speech_bubble(c, "I've never been to the Philippines.", 540, 640, 520, 42, tail=(0, 1), p=appear(S.t, S.at(0, 0.35)))
    ke, kp = "smug", "idle"
    if S.t >= S.L(1): ke, kp = "angry", "point"
    if S.t >= S.L(2): ke, kp = "worried", "idle"
    KAPIT(c, S, ke, kp, x=870, s=0.9)
    if S.on(1):
        text(c, "TRAYDOR!", 840, 860, MARKER, 70, RED, outline=WHITE, outline_w=8, rot=0.08, scale=appear(S.t, S.at(1, 0.2)))
        stamp(c, "UNFOLLOW", 540, 810, appear(S.t, S.at(1, 0.5)), RED, 44, rot=-0.1)
    be, bp = "smile", "idle"
    if S.t >= S.L(2): be, bp = "laugh", "wave"
    BIDA(c, S, be, bp, x=210, s=0.9)
    if S.t >= S.L(2):
        bowl(c, 540, 700, appear(S.t, S.at(2, 0.55)), "SINIGANG", col=(0.85, 0.7, 0.35))
        speech_bubble(c, "Kain tayo!", 250, 640, 300, 44, tail=(0, 1), p=appear(S.t, S.at(2, 0.6)))


def scene_r3(c, S):
    # 0 N teacher library  1 KAPIT confused  2 BIDA "tunay na Pinoy Pride"
    header(c, S, "ROUND 3", "Ang tunay na bida")
    bookshelf(c, 640, 770, appear(S.t, S.at(0, 0.35)))
    figure(c, 430, 1180, 0.8, (0.85, 0.4, 0.6), "dipo" if False else "plain", "happy", "hold", t=S.T, facing=1, bob=False,
           prop="book", alpha=fade(S.t, S.at(0, 0.15)))
    pill(c, "Teacher", 430, 1240, (0.85, 0.4, 0.6), 28, alpha=fade(S.t, S.at(0, 0.2)))
    if S.t >= S.at(0, 0.8):
        q = appear(S.t, S.at(0, 0.8))
        c.save(); pop_at(c, 640, 985, q)
        rrect(c, 520, 950, 240, 70, 14); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
        text(c, "0 posts", 640, 998, SANS, 32, GREY, bold=True); c.restore()
    ke = "worried" if S.t >= S.L(1) else "smug"
    KAPIT(c, S, ke, "shrug" if S.t >= S.L(1) else "idle", x=900, s=0.85)
    if S.on(1): text(c, "?", 900, 760, MARKER, 130, ORANGE, scale=appear(S.t, S.at(1, 0.1)))
    BIDA(c, S, "happy" if S.t >= S.L(2) else "smile", "point" if S.t >= S.L(2) else "idle", x=180, s=0.85)
    if S.t >= S.at(2, 0.3):
        q = appear(S.t, S.at(2, 0.3))
        c.save(); pop_at(c, 430, 760, q)
        c.arc(430, 760, 70, 0, 2 * math.pi); c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
        heart(c, 430, 770, 40, RED, fill=True)
        c.move_to(390, 694); c.line_to(410, 640); c.line_to(450, 640); c.line_to(470, 694); c.set_source_rgb(*BLUE); c.set_line_width(10); c.stroke()
        c.restore()
        text(c, "TUNAY NA PINOY PRIDE", 540, 520, MARKER, 56, GREEN_B, scale=appear(S.t, S.at(2, 0.5)))


def scene_lesson(c, S):
    # 0 N pinagkaiba  1 KAPIT realises
    if S.t < S.at(0, 0.2):
        text(c, "ANO ANG", 540, 700, MARKER, 110, INK, scale=appear(S.t, 0.05))
        text(c, "PINAGKAIBA?", 540, 850, MARKER, 130, YELLOW, outline=INK, outline_w=12, scale=appear(S.t, 0.25), rot=-0.02)
        return
    if S.t < S.L(1):
        a = fade(S.t, S.at(0, 0.2))
        card(c, 90, 460, 420, 460, r=26, alpha=a)
        text(c, "SIKAT SA", 300, 540, MARKER, 52, GREY, alpha=a); text(c, "ABROAD", 300, 600, MARKER, 52, GREY, alpha=a)
        STAR(c, S, 300, 880, 0.55, alpha=a * 0.8)
        card(c, 570, 460, 420, 460, r=26, alpha=fade(S.t, S.at(0, 0.55)))
        text(c, "NASA KANTO", 780, 540, MARKER, 52, GREEN_B, alpha=fade(S.t, S.at(0, 0.55)))
        text(c, "LANG NATIN", 780, 600, MARKER, 52, GREEN_B, alpha=fade(S.t, S.at(0, 0.55)))
        figure(c, 780, 880, 0.55, (0.85, 0.4, 0.6), "plain", "happy", "hold", t=S.T, bob=False, prop="book", alpha=fade(S.t, S.at(0, 0.6)))
        if S.t >= S.at(0, 0.75):
            heart(c, 780, 680, 40, RED, fill=True)
            text(c, "Pinoy Pride din!", 540, 1060, HAND, 60, GREEN_B, bold=True, scale=appear(S.t, S.at(0, 0.75)))
        return
    KAPIT(c, S, "happy", "cheer" if S.t >= S.at(1, 0.6) else "idle", x=540, y=1200, s=1.1)
    for i in range(5):
        t0 = S.at(1, 0.55 + i * 0.07)
        if S.t > t0: heart(c, 380 + i * 80, 760 - (S.t - t0) * 40, 28, RED, fill=True)
    text(c, "Proud,", 540, 420, MARKER, 70, GREEN_B, scale=appear(S.t, S.at(1, 0.5)))
    text(c, "kahit hindi viral.", 540, 510, MARKER, 62, GREEN_B, scale=appear(S.t, S.at(1, 0.6)))


def scene_ending(c, S):
    # 0 N "Kasi ang tunay na Pinoy Pride, hindi lang sinasabi..."  1/2 BIDA+KAPIT "Ginagawa!"  3 N CTA
    tt = S.t
    if tt < S.L(3):
        BIDA(c, S, "happy" if tt >= S.L(1) else "smile", "flag", x=420, y=1180, prop="flag")
        KAPIT(c, S, "happy" if tt >= S.L(1) else "smile", "flagL", x=660, y=1180)
        if tt < S.L(1):
            text(c, "Ang tunay na Pinoy Pride,", 540, 420, HAND, 58, INK, bold=True, alpha=fade(tt, S.at(0, 0.05)))
            text(c, "hindi lang sinasabi...", 540, 500, HAND, 58, INK, bold=True, alpha=fade(tt, S.at(0, 0.5)))
        else:
            banner(c, "GINAGAWA!", 540, 450, appear(tt, S.L(1)), RED, BLUE, 120)
            confetti(c, tt, S.L(1), seed=11, n=70)
        return
    confetti(c, tt, S.L(1), seed=11, n=70)
    BIDA(c, S, "happy", "wave", x=250, y=1180)
    KAPIT(c, S, "happy", "wave", x=830, y=1180)
    text(c, "Sino ang", 540, 300, MARKER, 80, INK, scale=appear(tt, S.L(3)))
    text(c, "PINOY PRIDE", 540, 410, MARKER, 96, YELLOW, outline=INK, outline_w=10, scale=appear(tt, S.L(3) + 0.15))
    text(c, "sa buhay mo?", 540, 510, MARKER, 70, INK, scale=appear(tt, S.L(3) + 0.3))
    for i, (lab, col) in enumerate([("Nanay?", RED), ("Teacher?", BLUE), ("Tita sa Dubai?", GREEN_B)]):
        pill(c, lab, 540, 620 + i * 80, col, 36, alpha=fade(tt, S.at(3, 0.35 + i * 0.12)))
    text(c, "Comment mo!", 540, 940, HAND, 66, INK, bold=True, scale=appear(tt, S.at(3, 0.7)))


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
        CAPS.append((s, e, o, "BIDA & KAPIT" if both else x["spk"]))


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
                col = {"BIDA": (0.13, 0.55, 0.28), "KAPIT": (1.0, 0.55, 0.1)}.get(spk, (0.45, 0.2, 0.6))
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
                        f"{ROOT}/out/ep4_pinoy_pride_tiktok.mp4"], check=True)
        print("done")
