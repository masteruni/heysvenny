"""EP2 'Diskarte vs. Diploma' TikTok renderer (1080x1920), same doodle style as EP1.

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
SPEED = 1.12   # snappier TikTok pacing (pitch preserved)


def read_wav(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-af", f"atempo={SPEED}", "-ac", "1", "-ar", str(SR),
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


def tighten(a, max_pause=0.26):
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
GAP, SEC_LEAD = 0.12, 0.4
sections, order = {}, []
t, prev = 0.15, None
for l in lines:
    if l["sec"] != prev:
        if prev is not None: t += 0.25 + (0.45 if prev.startswith("ROUND") else 0.0)
        sections[l["sec"]] = {"start": t, "lines": []}; order.append(l["sec"])
        t += SEC_LEAD if prev is not None else 0.0
        prev = l["sec"]
    sec = sections[l["sec"]]
    st = sec["lines"][-1]["start"] if l["id"] == 15 else t       # both say "Hindi!" together
    d = len(clips[l["id"]]) / SR
    sec["lines"].append(dict(id=l["id"], spk=l["spk"], text=l["text"], start=st, dur=d))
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


# ------------------------------------------------------------------ cast
DX, KX, FY = 250, 800, 1180


def DIPO(c, S, expr="smile", pose="idle", x=DX, y=FY, s=1.0, **kw):
    return figure(c, x, y, s, PURPLE, "dipo", expr, pose, talk=talk("DIPO", S.T), t=S.T, facing=1, **kw)


def KART(c, S, expr="smile", pose="idle", x=KX, y=FY, s=1.0, **kw):
    return figure(c, x, y, s, DGREEN, "kart", expr, pose, talk=talk("KART", S.T), t=S.T + 1.3, facing=-1, **kw)


def header(c, S, label, sub=None):
    round_box(c, label, 540, 300, appear(S.t, 0.1), size=84)
    if sub: text(c, sub, 540, 420, HAND, 50, INK, bold=True, alpha=fade(S.t, 0.35))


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


# ------------------------------------------------------------------ scenes
def scene_hook(c, S):
    p1 = appear(S.t, 0.05)
    ctext(c, [("DISKARTE", DGREEN), (" o ", INK)], 540, 330, MARKER, 104, scale=p1)
    text(c, "DIPLOMA?", 540, 470, MARKER, 118, PURPLE, scale=appear(S.t, 0.35))
    if S.at(0, 0.55) < S.t < S.L(1) + 0.3:
        ctext(c, [("2 PINOY. ", INK), ("1 TAMA?", YELLOW)], 540, 590, MARKER, 66, scale=appear(S.t, S.at(0, 0.55)),
              alpha=1 - fade(S.t, S.L(1) - 0.1, 0.35))
    DIPO(c, S, "happy" if S.t >= S.L(1) else "smile", "fist" if S.on(1) else "idle", alpha=fade(S.t, 0.2))
    KART(c, S, "smug" if S.t >= S.L(2) else "smile", "hips" if S.t >= S.L(2) else "idle", alpha=fade(S.t, 0.3))
    pill(c, "DIPO", DX, 1240, PURPLE, 36, alpha=fade(S.t, 0.3))
    pill(c, "KART", KX, 1240, DGREEN, 36, alpha=fade(S.t, 0.4))
    if S.t >= S.L(1):  # diploma + ribbon
        q = appear(S.t, S.at(1, 0.15))
        c.save(); pop_at(c, DX, 610, q)
        rrect(c, DX - 110, 580, 220, 60, 28); c.set_source_rgb(0.98, 0.95, 0.85); c.fill_preserve()
        c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
        c.rectangle(DX - 12, 580, 24, 60); c.set_source_rgb(*RED); c.fill()
        c.restore()
        pill(c, "CUM LAUDE", DX, 690, YELLOW, 30, color=INK, alpha=fade(S.t, S.at(1, 0.5)))
    if S.t >= S.L(2):  # little shop
        q = appear(S.t, S.at(2, 0.4))
        c.save(); pop_at(c, KX, 600, q)
        c.move_to(KX - 110, 580); c.line_to(KX + 110, 580); c.line_to(KX + 90, 540); c.line_to(KX - 90, 540); c.close_path()
        c.set_source_rgb(*RED); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
        c.rectangle(KX - 90, 580, 180, 80); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
        text(c, "SARI-SARI", KX, 635, MARKER, 34, DGREEN)
        c.restore()
        pill(c, "SARILING NEGOSYO", KX, 710, DGREEN, 28, alpha=fade(S.t, S.at(2, 0.6)))


def scene_r1(c, S):
    header(c, S, "ROUND 1", "Job interview")
    # interviewer at desk
    q = appear(S.t, 0.3)
    c.save(); pop_at(c, 540, 700, q)
    mini(c, 540, 760, 0.55, body=GREY, expr="smile", pose="idle", t=S.T)
    c.rectangle(400, 700, 280, 90); c.set_source_rgb(0.75, 0.55, 0.35); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    pill(c, "HIRING: Sales Trainee", 540, 520, INK, 28)
    c.restore()
    de, dp = "nervous", "idle"
    if S.t >= S.L(0) + S.ls[0]["dur"] * 0.55: de, dp = "smile", "fist"
    if S.t >= S.L(2): de, dp = "happy", "cheer"
    DIPO(c, S, de, dp, sweat=S.on(0) and S.t < S.at(0, 0.5))
    ke, kp = "smile", "idle"
    if S.t >= S.L(1): ke, kp = "smug", "hips"
    if S.t >= S.at(2, 0.35): ke, kp = "sad", "sad"
    KART(c, S, ke, kp)
    if S.t >= S.L(2):
        stamp(c, "HIRED!", DX, 640, appear(S.t, S.at(2, 0.3)), DGREEN, 58)
        pill(c, "trainee", DX, 730, PURPLE, 26, alpha=fade(S.t, S.at(2, 0.35)))
        note(c, "Requirement: College graduate", KX - 20, 660, appear(S.t, S.at(2, 0.35)), RED, 34, 360,
             fill=(1, 0.97, 0.9), rot=0.04)
    if S.t >= S.at(2, 0.62):
        dim(c, 0.85 * fade(S.t, S.at(2, 0.62)))
        note(c, "May mga pinto talagang diploma ang susi.", 540, 860, appear(S.t, S.at(2, 0.65)), PURPLE, 54, 880)


def phone(c, x, y, p, top, body, col):
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    rrect(c, x - 130, y - 190, 260, 380, 34); c.set_source_rgb(*INK); c.fill()
    rrect(c, x - 116, y - 176, 232, 352, 24); c.set_source_rgb(1, 1, 1); c.fill()
    text(c, top, x, y - 120, SANS, 26, GREY, bold=True)
    text(c, body, x, y + 10, MARKER, 52, col, rot=-0.06)
    for i in range(3):
        rrect(c, x - 90 + i * 64, y + 70, 52, 52, 8); c.set_source_rgb(*(YELLOW, BLUE, RED)[i]); c.fill()
    c.restore()


def scene_r2(c, S):
    header(c, S, "ROUND 2", "Negosyo")
    phone(c, KX - 10, 610, appear(S.t, S.at(0, 0.1)), "Kart's Online Shop", "SOLD OUT!", RED)
    ke, kp = "happy", "cheer"
    if S.t >= S.L(1): ke, kp = "smile", "idle"
    if S.t >= S.L(2): ke, kp = "shock", "shrug"
    if S.t >= S.L(3): ke, kp = "happy", "point"
    KART(c, S, ke, kp)
    de, dp = "smile", "idle"
    if S.t >= S.L(1): de, dp = "happy", "clap" if S.t < S.at(1, 0.25) else "hold"
    if S.t >= S.L(3): de, dp = "happy", "point"
    DIPO(c, S, de, dp)
    if S.t >= S.at(1, 0.25):
        q = appear(S.t, S.at(1, 0.25))
        c.save(); pop_at(c, DX + 20, 600, q)
        card(c, DX - 170, 470, 380, 270, fill=(1, 0.98, 0.88), r=14, lw=4)
        c.set_source_rgba(*E.RULE, 0.9); c.set_line_width(2)
        for i in range(4): c.move_to(DX - 160, 530 + i * 60); c.line_to(DX + 200, 530 + i * 60); c.stroke()
        for i, (lab, frac) in enumerate([("PUHUNAN", 0.35), ("KITA", 0.6), ("BUWIS", 0.85)]):
            a = fade(S.t, S.at(1, frac))
            text(c, lab, DX - 140, 570 + i * 62, HAND, 44, INK, align="left", bold=True, alpha=a)
            if a > 0: check(c, DX + 150, 555 + i * 62, 40, DGREEN, 6, p=fade(S.t, S.at(1, frac), 0.4))
        c.restore()
    if S.on(2):
        text(c, "?!", KX + 110, 880, MARKER, 110, YELLOW, outline=INK, outline_w=10, scale=appear(S.t, S.L(2)))
    if S.t >= S.L(3):  # Kart offers a skill trade
        q = appear(S.t, S.at(3, 0.05))
        c.save(); pop_at(c, 540, 930, q)
        rrect(c, 400, 880, 280, 100, 50); c.set_source_rgb(*YELLOW); c.fill_preserve()
        c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
        text(c, "DEAL!", 540, 952, MARKER, 66, INK)
        c.restore()
        if S.t >= S.at(3, 0.35):
            pill(c, "turo: BUWIS", DX, 1300 - 60, PURPLE, 28, alpha=fade(S.t, S.at(3, 0.35)))
        if S.t >= S.at(3, 0.65):
            pill(c, "turo: MAGBENTA", KX, 1300 - 60, DGREEN, 28, alpha=fade(S.t, S.at(3, 0.65)))


def efan(c, x, y, ang, spinning):
    """Stand fan with base at (x, y)."""
    c.save(); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgb(*INK); c.set_line_width(8)
    c.move_to(x, y - 20); c.line_to(x, y - 230); c.stroke()
    c.save(); c.translate(x, y - 10); c.scale(1, 0.25); c.arc(0, 0, 80, 0, 2 * math.pi); c.restore()
    c.set_source_rgb(0.3, 0.5, 0.85); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    hx, hy = x, y - 300
    for i in range(3):
        a = ang + i * 2 * math.pi / 3
        c.save(); c.translate(hx, hy); c.rotate(a)
        c.move_to(0, 0); c.curve_to(30, -20, 70, -10, 70, 10); c.curve_to(60, 30, 20, 20, 0, 0)
        c.set_source_rgba(0.55, 0.78, 0.95, 0.9); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()
        c.restore()
    c.arc(hx, hy, 82, 0, 2 * math.pi); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    for i in range(8):
        a = i * math.pi / 4
        c.move_to(hx, hy); c.line_to(hx + math.cos(a) * 82, hy + math.sin(a) * 82)
    c.set_line_width(1.5); c.stroke()
    c.arc(hx, hy, 12, 0, 2 * math.pi); c.set_source_rgb(*RED); c.fill()
    if spinning:
        c.set_source_rgba(*INK, 0.5); c.set_line_width(3)
        for r in (100, 115):
            c.arc(hx, hy, r, -0.6, 0.3); c.stroke()
    c.restore()


def scene_r3(c, S):
    header(c, S, "ROUND 3", "Electric fan ni Lola")
    t_spin = S.at(0, 0.5)
    spinning = S.t >= t_spin
    ang = (S.t - t_spin) * 14 if spinning else 0.4
    fx, fy = 470, 1180
    efan(c, fx, fy, ang, spinning)
    # Lola
    hot = not spinning
    figure(c, 640, 1180, 0.62, (0.85, 0.4, 0.6), "lola", "worried" if hot else "happy", "wave" if not hot else "idle",
           t=S.T, facing=-1, bob=False, sweat=hot)
    if not hot:
        for i in range(3):
            t0 = t_spin + 0.3 + i * 0.25
            if S.t > t0: heart(c, 610 + i * 40, 900 - (S.t - t0) * 40, 18, RED, fill=True)
    if hot: text(c, "Ang init!", 670, 830, HAND, 44, RED, bold=True, alpha=fade(S.t, 0.4))
    # Kart with barbecue stick
    KART(c, S, "smug" if S.t >= S.L(0) else "smile", "point" if S.on(0) else "idle", x=880)
    if S.on(0) and S.t < t_spin + 0.6:
        c.set_source_rgb(0.6, 0.42, 0.2); c.set_line_width(6)
        c.move_to(800, 900); c.line_to(fx + 40, fy - 300); c.stroke()
        text(c, "barbecue stick", 700, 860, HAND, 32, GREY, bold=True)
    de, dp = "smile", "idle"
    if S.t >= S.L(1): de, dp = "smile", "point"
    DIPO(c, S, de, dp, x=170, s=0.9)
    if S.t >= S.at(1, 0.15):
        note(c, "Sira: CAPACITOR", 300, 640, appear(S.t, S.at(1, 0.15)), PURPLE, 42, 380)
        c.set_source_rgb(*PURPLE); c.set_line_width(5)
        c.move_to(330, 690); c.line_to(fx - 15, fy - 160); c.stroke()
    if S.t >= S.at(1, 0.65):
        note(c, "Palitan = hindi na mauulit", 300, 760, appear(S.t, S.at(1, 0.65)), DGREEN, 38, 420)


def door_gear(c, S, t0):
    q = appear(S.t, t0)
    c.save(); pop_at(c, 540, 760, q)
    # door frame
    c.rectangle(380, 560, 320, 420); c.set_source_rgb(0.95, 0.93, 0.88); c.fill_preserve()
    c.set_source_rgb(*INK); c.set_line_width(6); c.stroke()
    # gear inside
    gx, gy, r = 540, 770, 80
    c.save(); c.translate(gx, gy); c.rotate(S.T * 1.5)
    for i in range(10):
        c.save(); c.rotate(i * math.pi / 5); c.rectangle(-14, -r - 22, 28, 30); c.restore()
    c.arc(0, 0, r, 0, 2 * math.pi)
    c.set_source_rgb(*DGREEN); c.fill()
    c.arc(0, 0, 26, 0, 2 * math.pi); c.set_source_rgb(0.95, 0.93, 0.88); c.fill()
    c.restore()
    # door leaf swinging open
    op = ease_in_out((S.t - t0 - 0.3) / 0.8)
    w = 320 * (1 - 0.75 * op)
    c.move_to(380, 560); c.line_to(380 + w, 560 + 30 * op); c.line_to(380 + w, 980 - 30 * op); c.line_to(380, 980); c.close_path()
    c.set_source_rgb(*PURPLE); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    c.arc(380 + w - 26, 770, 9, 0, 2 * math.pi); c.set_source_rgb(*YELLOW); c.fill()
    c.restore()
    text(c, "DIPLOMA", 540, 530, MARKER, 56, PURPLE, alpha=fade(S.t, t0 + 0.2))
    text(c, "= nagbubukas ng pinto", 540, 1060, HAND, 46, PURPLE, bold=True, alpha=fade(S.t, t0 + 0.6))
    text(c, "DISKARTE", 540, 1130, MARKER, 56, DGREEN, alpha=fade(S.t, t0 + 1.4))
    text(c, "= nagpapatakbo sa loob", 540, 1190, HAND, 46, DGREEN, bold=True, alpha=fade(S.t, t0 + 1.6))


def scene_lesson(c, S):
    if S.t < S.L(1):
        text(c, "HINDI SILA MAGKALABAN", 540, 330, MARKER, 66, INK, scale=appear(S.t, S.at(0, 0.0)))
        door_gear(c, S, S.at(0, 0.3))
        return
    if S.t < S.L(2):
        # respect for people who didn't get the chance to study
        a = fade(S.t, S.L(1))
        text(c, "Hindi lahat nabigyan", 540, 330, MARKER, 62, INK, alpha=a)
        text(c, "ng pagkakataong mag-aral", 540, 410, MARKER, 56, INK, alpha=a)
        KART(c, S, "smile", "hold", x=400, y=1060, s=0.85)
        # box he's carrying
        c.rectangle(440, 700, 110, 80); c.set_source_rgb(0.8, 0.6, 0.35); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
        for i, (bx, col) in enumerate([(640, (0.85, 0.4, 0.6)), (730, GREY), (810, (0.95, 0.6, 0.15))]):
            mini(c, bx, 1060, 0.5 if i else 0.62, body=col, expr="happy", pose="idle", t=S.T, alpha=fade(S.t, S.L(1) + 0.3 + i * 0.15))
        heart(c, 730, 700, 34, RED, fill=True)
        note(c, "Para sa marami, diskarte ang naging paaralan.", 540, 1180, appear(S.t, S.at(1, 0.5)), DGREEN, 46, 900)
        return
    if S.t < S.L(3):
        text(c, "Pero may trabahong", 540, 330, MARKER, 64, INK, scale=appear(S.t, S.L(2)))
        text(c, "kailangan ng diploma", 540, 410, MARKER, 60, PURPLE, scale=appear(S.t, S.L(2) + 0.2))
        jobs = [("DOKTOR", RED), ("NURSE", BLUE), ("ENGINEER", (0.95, 0.6, 0.15)), ("TEACHER", DGREEN)]
        for i, (lab, col) in enumerate(jobs):
            x = 170 + i * 245; a = fade(S.t, S.at(2, 0.15 + i * 0.12))
            mini(c, x, 900, 0.7, body=col, expr="smile", pose="idle", t=S.T + i, alpha=a)
            pill(c, lab, x, 960, col, 26, alpha=a)
            if a > 0:
                card(c, x - 50, 990, 100, 64, fill=(1, 1, 0.95), r=8, lw=3, sh=3, alpha=a)
                text(c, "LICENSE", x, 1030, SANS, 16, INK, bold=True, alpha=a)
        if S.t >= S.at(2, 0.6):
            q = appear(S.t, S.at(2, 0.62))
            c.save(); pop_at(c, 170, 690, q)
            rrect(c, 105, 650, 130, 90, 26); c.set_source_rgb(0.9, 0.1, 0.1); c.fill()
            c.move_to(155, 670); c.line_to(195, 695); c.line_to(155, 720); c.close_path(); c.set_source_rgb(1, 1, 1); c.fill()
            text(c, "?", 265, 720, MARKER, 80, RED)
            c.restore()
            note(c, "Gusto mo bang ang doktor mo, nag-aral lang sa YouTube?", 540, 1160, appear(S.t, S.at(2, 0.6)), INK, 46, 900)
        return
    # both: "Hindi!"
    DIPO(c, S, "laugh", "shrug", x=330, y=1150)
    KART(c, S, "laugh", "shrug", x=750, y=1150)
    text(c, "HINDI!", 540, 560, MARKER, 190, RED, outline=INK, outline_w=12, rot=-0.05, scale=appear(S.t, S.L(3)))


def scene_ending(c, S):
    tt = S.t
    close = ease_out(tt / 0.6)
    dx = 400 - 120 * close; kx = 680 + 120 * close
    hi5 = tt > 0.6
    DIPO(c, S, "happy", "cheer" if hi5 else "idle", x=dx - 30, y=1150)
    KART(c, S, "happy", "cheer" if hi5 else "idle", x=kx + 30, y=1150)
    if hi5:
        text(c, "*clap*", 540, 700, HAND, 48, INK, bold=True, alpha=clamp(1.5 - (tt - 0.6)))
    if tt > 0.2:
        ctext(c, [("DISKARTE", DGREEN), (" + ", INK), ("DIPLOMA", PURPLE)], 540, 330, MARKER, 74, scale=appear(tt, 0.2))
        text(c, "= PINAKAMALAKAS", 540, 430, MARKER, 66, YELLOW, outline=INK, outline_w=8, scale=appear(tt, 0.5))
    tb = S.at(0, 0.45)
    if tt >= tb:
        for i, (lab, col, x) in enumerate([("TEAM DISKARTE", DGREEN, 290), ("TEAM DIPLOMA", PURPLE, 790)]):
            q = appear(tt, tb + i * 0.25)
            c.save(); pop_at(c, x, 560, q)
            rrect(c, x - 215, 515, 430, 96, 48); c.set_source_rgb(*col); c.fill()
            text(c, lab, x, 580, MARKER, 46, WHITE)
            c.restore()
        text(c, "Comment mo!", 540, 690, HAND, 58, INK, bold=True, scale=appear(tt, tb + 0.6))
    confetti(c, tt, S.at(0, 0.75), seed=7, n=60)
    text(c, "Ep. 1: \"2 Pinoy. 1 Patriot.\" nasa profile ko", 540, 1300, HAND, 38, GREY, bold=True,
         alpha=fade(tt, S.at(0, 0.8)))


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
for x in ALL:
    if x["id"] == 15: continue
    for s, e, o in chunks_for(x):
        CAPS.append((s, e, o, "DIPO & KART" if x["id"] == 14 else x["spk"]))


def draw_caption(c, T):
    for s, e, ch, spk in CAPS:
        if s <= T < e + 0.12:
            y = 1420
            size = 58
            font(c, SANS, size, bold=True)
            while text_w(c, ch) > 900 and size > 40:
                size -= 2; font(c, SANS, size, bold=True)
            w = text_w(c, ch)
            rrect(c, 540 - w / 2 - 26, y - size - 6, w + 52, size + 36, 18); c.set_source_rgba(*PAPER, 0.9); c.fill()
            text(c, ch, 540, y, SANS, size, INK, bold=True)
            if spk != "NARRATOR":
                col = {"DIPO": PURPLE, "KART": DGREEN}.get(spk, (0.35, 0.35, 0.35))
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

    for x in ALL: add(vo, clips[x["id"]] * (0.8 if x["id"] in (14, 15) else 1.0), x["start"])
    for k, name in enumerate(order):
        st = sections[name]["start"]
        if k: add(fx, sfx_whoosh(), st)
        if name.startswith("ROUND"): add(fx, sfx_pop(), st + 0.1)
    s1 = sections[[o for o in order if o.startswith("ROUND 1")][0]]
    add(fx, sfx_ding(), s1["lines"][2]["start"] + s1["lines"][2]["dur"] * 0.3)   # HIRED stamp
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
                        f"{ROOT}/out/ep2_diskarte_vs_diploma_tiktok.mp4"], check=True)
        print("done")
