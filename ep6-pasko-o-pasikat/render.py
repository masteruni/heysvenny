"""EP6 'Pasko o Pasikat?' TikTok renderer (1080x1920), same doodle style as EP1.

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
XGREEN = (0.13, 0.55, 0.28)


def lights(c, t, y=130):
    """String of Christmas lights across the top."""
    c.save(); c.set_source_rgb(*INK); c.set_line_width(3)
    c.move_to(0, y)
    for x in range(0, 1081, 60): c.line_to(x, y + 18 * math.sin(x / 60 * math.pi) ** 2)
    c.stroke()
    cols = [RED, YELLOW, XGREEN, BLUE]
    for i, x in enumerate(range(30, 1080, 60)):
        yy = y + 18 * math.sin(x / 60 * math.pi) ** 2 + 16
        on = (int(t * 3) + i) % 2 == 0
        c.save(); c.translate(x, yy); c.scale(1, 1.3)
        c.arc(0, 0, 11, 0, 2 * math.pi); c.restore()
        col = cols[i % 4]
        c.set_source_rgba(*col, 1.0 if on else 0.45); c.fill()
    c.restore()


def parol(c, x, y, r, t=0, p=1.0):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p); c.translate(x, y)
    # tails
    for k, col in enumerate([RED, YELLOW, XGREEN]):
        c.move_to(-20 + k * 20, r * 0.7)
        c.curve_to(-30 + k * 20, r * 1.2, -10 + k * 20 + math.sin(t * 3 + k) * 10, r * 1.5, -20 + k * 20, r * 2.0)
        c.set_source_rgb(*col); c.set_line_width(7); c.stroke()
    c.arc(0, 0, r * 1.05, 0, 2 * math.pi); c.set_source_rgb(*RED); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    c.move_to(0, -r)
    for k in range(1, 10):
        rr = r if k % 2 == 0 else r * 0.45
        a = -math.pi / 2 + k * math.pi / 5
        c.line_to(math.cos(a) * rr, math.sin(a) * rr)
    c.close_path()
    glow = 0.85 + 0.15 * math.sin(t * 4)
    c.set_source_rgb(1, 0.85 * glow, 0.2); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    c.restore()


def speaker(c, x, y, t, p=1.0):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    rrect(c, x - 70, y - 110, 140, 220, 16); c.set_source_rgb(0.15, 0.15, 0.18); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    for cy, rr in [(y - 50, 28), (y + 40, 44)]:
        pulse = 1 + 0.08 * math.sin(t * 18)
        c.arc(x, cy, rr * pulse, 0, 2 * math.pi); c.set_source_rgb(0.5, 0.5, 0.55); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    c.restore()
    for k in range(3):
        ph = (t * 1.5 + k / 3) % 1
        text(c, "~", x + 80 + ph * 120, y - 60 - ph * 140, MARKER, 70, [RED, XGREEN, BLUE][k], alpha=1 - ph)


def calendar_sm(c, x, y, top, big, p=1.0):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    card(c, x - 100, y - 95, 200, 190, r=16)
    rrect(c, x - 100, y - 95, 200, 55, 16); c.set_source_rgb(*RED); c.fill(); c.rectangle(x - 100, y - 60, 200, 20); c.fill()
    text(c, top, x, y - 55, SANS, 28, WHITE, bold=True)
    text(c, big, x, y + 65, MARKER, 90, INK)
    c.restore()


def plate(c, x, y, r, food):
    c.save(); c.translate(x, y)
    c.save(); c.scale(1, 0.45); c.arc(0, 0, r, 0, 2 * math.pi); c.restore()
    c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()
    c.save(); c.scale(1, 0.45); c.arc(0, -6, r * 0.65, 0, 2 * math.pi); c.restore()
    c.set_source_rgb(*food); c.fill()
    c.restore()


def table(c, x, y, w, foods, p=1.0):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    c.rectangle(x - w / 2, y, w, 26); c.set_source_rgb(0.6, 0.4, 0.22); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    c.move_to(x - w / 2 + 20, y + 26); c.line_to(x - w / 2 + 20, y + 140); c.move_to(x + w / 2 - 20, y + 26); c.line_to(x + w / 2 - 20, y + 140); c.stroke()
    n = len(foods); cols = max(1, min(n, 6)); rows = (n + cols - 1) // cols
    for i, f in enumerate(foods):
        r, col = divmod(i, cols)
        px = x - w / 2 + (col + 0.5) * w / cols
        plate(c, px, y - 10 - r * 40, min(46, w / cols * 0.42), f)
    c.restore()


def credit_card(c, x, y, p=1.0):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p); c.translate(x, y); c.rotate(-0.12)
    rrect(c, -110, -70, 220, 140, 16); c.set_source_rgb(0.2, 0.35, 0.75); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    rrect(c, -80, -30, 46, 34, 6); c.set_source_rgb(*YELLOW); c.fill()
    text(c, "**** 2026", 10, 45, SANS, 26, WHITE, bold=True)
    c.restore()


def door(c, x, y, p=1.0):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    c.rectangle(x - 110, y - 330, 220, 330); c.set_source_rgb(0.55, 0.33, 0.18); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    c.arc(x + 75, y - 160, 9, 0, 2 * math.pi); c.set_source_rgb(*YELLOW); c.fill()
    # wreath
    c.arc(x, y - 250, 40, 0, 2 * math.pi); c.set_source_rgb(*XGREEN); c.set_line_width(16); c.stroke()
    c.arc(x, y - 212, 9, 0, 2 * math.pi); c.set_source_rgb(*RED); c.fill()
    c.restore()


def giftbox(c, x, y, s=1.0, p=1.0):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p); c.translate(x, y); c.scale(s, s)
    c.rectangle(-45, -40, 90, 80); c.set_source_rgb(*RED); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    c.rectangle(-8, -40, 16, 80); c.set_source_rgb(*YELLOW); c.fill()
    c.move_to(0, -40); c.curve_to(-30, -75, -45, -45, 0, -40); c.curve_to(30, -75, 45, -45, 0, -40)
    c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()
    c.restore()


def scene_hook(c, S):
    # 0 N "Setyembre pa lang... Pasko na?..."  1 N "Meet Pat... at si Nash."  2 PAT  3 NASH
    lights(c, S.T)
    text(c, "PASKO", 540, 330, MARKER, 150, RED, outline=INK, outline_w=14, scale=max(appear(S.t, 0.0, 0.25), 0.7 if S.t < 0.05 else 0), rot=-0.03)
    text(c, "o PASIKAT?", 540, 470, MARKER, 110, XGREEN, outline=INK, outline_w=12, scale=max(appear(S.t, 0.12, 0.3), 0.7 if S.t < 0.05 else 0), rot=-0.03)
    if S.t < S.L(1) + 0.3:
        calendar_sm(c, 540, 760, "SETYEMBRE", "1", appear(S.t, S.at(0, 0.05)))
        parol(c, 820, 760, 90, S.T, appear(S.t, S.at(0, 0.25)))
        parol(c, 260, 760, 70, S.T + 1, appear(S.t, S.at(0, 0.35)))
    if S.t >= S.L(1):
        PAT(c, S, "happy" if S.t >= S.L(2) else "smile", "wave" if S.on(2) else "idle", alpha=fade(S.t, S.L(1)))
        NASH(c, S, "smug" if S.t < S.L(3) else "happy", "fist" if S.t >= S.L(3) else "idle", crown=S.t >= S.at(3, 0.6), alpha=fade(S.t, S.at(1, 0.5)))
        pill(c, "PAT", PX, 1250, BLUE, 40, alpha=fade(S.t, S.at(1, 0.2)))
        pill(c, "NASH", NX, 1250, RED, 40, alpha=fade(S.t, S.at(1, 0.6)))
    if S.t >= S.L(2):
        parol(c, PX, 680, 60, S.T, appear(S.t, S.at(2, 0.4)))
    if S.t >= S.L(3):
        text(c, "TALO KAYO!", NX - 10, 690, MARKER, 62, RED, outline=WHITE, outline_w=8, rot=0.06, scale=appear(S.t, S.at(3, 0.6)))


def scene_r1(c, S):
    # 0 N "Round one. September one."  1 NASH speaker  2 PAT parol with kids
    lights(c, S.T, 100)
    header(c, S, "ROUND 1", "Ber months")
    calendar_sm(c, 540, 610, "SEPT", "1", appear(S.t, S.at(0, 0.3)))
    ne, np_ = "smug", "idle"
    if S.t >= S.L(1): ne, np_ = "happy", "cheer"
    NASH(c, S, ne, np_, x=860, s=0.9)
    if S.t >= S.L(1):
        speaker(c, 660, 920, S.T, appear(S.t, S.at(1, 0.05)))
        if S.t >= S.at(1, 0.65):
            pill(c, "BER MONTHS NA!", 820, 770, RED, 32, alpha=fade(S.t, S.at(1, 0.65)))
    pe, pp = "smile", "idle"
    if S.t >= S.L(2): pe, pp = "happy", "hold"
    PAT(c, S, pe, pp, x=200, s=0.9)
    if S.t >= S.L(2):
        parol(c, 380, 760, 70, S.T, appear(S.t, S.at(2, 0.15)))
        for i in range(3):
            mini(c, 330 + i * 90, 1180, 0.45, body=[RED, XGREEN, YELLOW][i], expr="happy", pose="cheer" if i == 1 else "idle",
                 t=S.T + i, alpha=fade(S.t, S.at(2, 0.3 + i * 0.08)))
        pill(c, "LIBRE, PERO MASAYA!", 330, 1250, XGREEN, 28, alpha=fade(S.t, S.at(2, 0.7)))


def scene_r2(c, S):
    # 0 N "Round two. Noche Buena."  1 NASH 12 dishes / utang  2 PAT simple + guard
    lights(c, S.T, 100)
    header(c, S, "ROUND 2", "Noche Buena")
    foods = [(0.85, 0.3, 0.2), (0.95, 0.75, 0.3), (0.6, 0.35, 0.2), (0.9, 0.5, 0.6), (0.4, 0.7, 0.3), (0.95, 0.9, 0.6)] * 2
    if S.t >= S.L(1):
        table(c, 800, 900, 420, foods, appear(S.t, S.at(1, 0.05)))
        text(c, "12 PUTAHE!", 800, 700, MARKER, 64, RED, scale=appear(S.t, S.at(1, 0.15)))
        pill(c, "FOR THE GRAM", 800, 790, (0.6, 0.3, 0.8), 28, alpha=fade(S.t, S.at(1, 0.3)))
        if S.t >= S.at(1, 0.6):
            credit_card(c, 720, 1110, appear(S.t, S.at(1, 0.6)))
            stamp(c, "UTANG", 830, 1120, appear(S.t, S.at(1, 0.72)), RED, 60, rot=-0.15)
    ne, np_ = "smug", "idle"
    if S.t >= S.L(1): ne, np_ = "happy", "phone"
    if S.t >= S.at(1, 0.6): ne, np_ = "nervous", "idle"
    NASH(c, S, ne, np_, x=940, s=0.8, prop="phone" if np_ == "phone" else None, sweat=S.t >= S.at(1, 0.6))
    pe, pp = "smile", "idle"
    if S.t >= S.L(2): pe, pp = "happy", "hold"
    PAT(c, S, pe, pp, x=150, s=0.8)
    if S.t >= S.L(2):
        dim(c, 0.0)
        table(c, 290, 900, 250, [(0.85, 0.3, 0.2), (0.9, 0.5, 0.6), (1, 1, 1)], appear(S.t, S.at(2, 0.05)))
        for i, (lab, x) in enumerate([("spaghetti", 260), ("hamon", 330), ("puto", 400)]):
            pass
        pill(c, "spaghetti · hamon · puto", 290, 790, BLUE, 26, alpha=fade(S.t, S.at(2, 0.2)))
        mini(c, 470, 1180, 0.55, body=(0.25, 0.3, 0.55), expr="happy", pose="hold", t=S.T, alpha=fade(S.t, S.at(2, 0.55)))
        pill(c, "kuya guard", 470, 1250, (0.25, 0.3, 0.55), 26, alpha=fade(S.t, S.at(2, 0.6)))
        heart(c, 470, 920, 28, RED, fill=True) if S.t >= S.at(2, 0.7) else None


def scene_r3(c, S):
    # 0 N "Round three. Dumating ang mga inaanak."  1 NASH hides  2 PAT gift + Jollibee
    lights(c, S.T, 100)
    header(c, S, "ROUND 3", "Ang mga inaanak")
    door(c, 540, 1180, appear(S.t, S.at(0, 0.1)))
    for i in range(3):
        mini(c, 380 + i * 160 if i != 1 else 540, 1180 if i != 1 else 1180, 0.5, body=[RED, YELLOW, XGREEN][i], expr="happy", pose="wave",
             t=S.T + i, alpha=fade(S.t, S.at(0, 0.4 + i * 0.1))) if False else None
    for i, x in enumerate([400, 680]):
        mini(c, x, 1190, 0.5, body=[RED, XGREEN][i], expr="happy", pose="wave", t=S.T + i, alpha=fade(S.t, S.at(0, 0.45 + i * 0.1)))
    if S.t >= S.at(0, 0.6):
        speech_bubble(c, "NINONG!", 540, 640, 260, 52, tail=(0, 1), p=appear(S.t, S.at(0, 0.6)), family=MARKER, color=RED)
    # Nash hides behind the right edge
    if S.t >= S.L(1):
        hide = ease_in_out((S.t - S.L(1)) / 0.5)
        NASH(c, S, "nervous", "shrug", x=880 + 140 * hide, s=0.85, sweat=True)
        text(c, "WALA AKO!", 860, 760, MARKER, 74, RED, outline=WHITE, outline_w=8, rot=0.08, scale=appear(S.t, S.at(1, 0.4)))
    else:
        NASH(c, S, "smug", "idle", x=880, s=0.85)
    pe, pp = "smile", "idle"
    if S.t >= S.L(2): pe, pp = "happy", "hold"
    PAT(c, S, pe, pp, x=190, s=0.85)
    if S.t >= S.L(2):
        giftbox(c, 270, 900, 0.8, appear(S.t, S.at(2, 0.1)))
        if S.t >= S.at(2, 0.5):
            pill(c, "TARA, MAG-JOLLIBEE!", 300, 760, RED, 30, alpha=fade(S.t, S.at(2, 0.5)))


def scene_lesson(c, S):
    # 0 N "So, ano ang pinagkaiba?..."  1 NASH realises
    lights(c, S.T, 100)
    if S.t < S.at(0, 0.18):
        text(c, "ANO ANG", 540, 700, MARKER, 110, INK, scale=appear(S.t, 0.05))
        text(c, "PINAGKAIBA?", 540, 850, MARKER, 130, YELLOW, outline=INK, outline_w=12, scale=appear(S.t, 0.25), rot=-0.02)
        return
    if S.t < S.L(1):
        a = fade(S.t, S.at(0, 0.18))
        card(c, 90, 440, 420, 520, r=26, alpha=a)
        text(c, "PASKO NI NASH", 300, 520, MARKER, 46, RED, alpha=a)
        text(c, "PA-SIKAT", 300, 610, MARKER, 70, RED, alpha=a)
        credit_card(c, 300, 790, 0.9 * a)
        a2 = fade(S.t, S.at(0, 0.4))
        card(c, 570, 440, 420, 520, r=26, alpha=a2)
        text(c, "PASKO NI PAT", 780, 520, MARKER, 46, BLUE, alpha=a2)
        text(c, "PAGBIBIGAY", 780, 610, MARKER, 48, XGREEN, alpha=a2)
        giftbox(c, 780, 800, 1.2, a2)
        if S.t >= S.at(0, 0.7):
            heart(c, 540, 1080, 60, RED, fill=True)
            text(c, "Kailangan lang ng puso.", 540, 1200, HAND, 60, INK, bold=True, scale=appear(S.t, S.at(0, 0.7)))
        return
    NASH(c, S, "happy", "cheer" if S.t >= S.at(1, 0.6) else "idle", x=540, y=1200, s=1.1)
    for i in range(5):
        t0 = S.at(1, 0.55 + i * 0.07)
        if S.t > t0: heart(c, 380 + i * 80, 760 - (S.t - t0) * 40, 28, RED, fill=True)
    text(c, "Hindi pa-sikat,", 540, 420, MARKER, 66, RED, scale=appear(S.t, S.at(1, 0.4)))
    text(c, "pagbibigay pala.", 540, 510, MARKER, 66, XGREEN, scale=appear(S.t, S.at(1, 0.6)))


def scene_ending(c, S):
    # 0 N "Kasi ang tunay na Paskong Pinoy..."  1/2 PAT+NASH "Ginagawa!"  3 N CTA
    tt = S.t
    lights(c, S.T, 100)
    if tt < S.L(3):
        PAT(c, S, "happy" if tt >= S.L(1) else "smile", "flag", x=420, y=1180)
        NASH(c, S, "happy" if tt >= S.L(1) else "smile", "flagL", x=660, y=1180)
        parol(c, 540, 740, 75, S.T)
        if tt < S.L(1):
            text(c, "Ang tunay na Paskong Pinoy,", 540, 420, HAND, 56, INK, bold=True, alpha=fade(tt, S.at(0, 0.05)))
            text(c, "hindi lang sinasabi...", 540, 500, HAND, 56, INK, bold=True, alpha=fade(tt, S.at(0, 0.5)))
        else:
            banner(c, "GINAGAWA!", 540, 450, appear(tt, S.L(1)), RED, XGREEN, 120)
            confetti(c, tt, S.L(1), seed=17, n=70)
        return
    confetti(c, tt, S.L(1), seed=17, n=70)
    PAT(c, S, "happy", "wave", x=250, y=1180)
    NASH(c, S, "happy", "wave", x=830, y=1180)
    text(c, "Ano ang pinaka-Pinoy na", 540, 330, MARKER, 60, INK, scale=appear(tt, S.L(3)))
    text(c, "CHRISTMAS TRADITION", 540, 430, MARKER, 74, RED, outline=INK, outline_w=8, scale=appear(tt, S.L(3) + 0.15))
    text(c, "sa pamilya niyo?", 540, 520, MARKER, 60, INK, scale=appear(tt, S.L(3) + 0.3))
    text(c, "Comment mo!", 540, 650, HAND, 66, INK, bold=True, scale=appear(tt, S.at(3, 0.4)))
    parol(c, 540, 860, 70, S.T, appear(tt, S.at(3, 0.5)))
    text(c, "MERRY CHRISTMAS!", 540, 1330, MARKER, 56, XGREEN, alpha=fade(tt, S.at(3, 0.65)))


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
                        f"{ROOT}/out/ep6_pasko_o_pasikat_tiktok.mp4"], check=True)
        print("done")
