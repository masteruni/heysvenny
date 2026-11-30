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
    # first ~3 s: the surprising fact
    calendar(c, 540, 640, appear(S.t, 0.05))
    pill(c, "BONIFACIO DAY", 540, 830, RED, 40, alpha=fade(S.t, 0.3))
    if S.t >= S.at(0, 0.35):
        p = appear(S.t, S.at(0, 0.35))
        text(c, "WALANG OPISYAL NA", 540, 300, MARKER, 74, INK, scale=p)
        text(c, "NATIONAL HERO?!", 540, 420, MARKER, 104, YELLOW, outline=INK, outline_w=10, scale=appear(S.t, S.at(0, 0.5)),
             rot=-0.03)
    if S.t >= S.L(1) - 0.2:
        dim(c, 0.0)
        PAT(c, S, "happy" if S.t >= S.L(1) else "smile", "hold" if S.t >= S.L(1) else "idle",
            prop="book" if S.t >= S.L(1) else None, alpha=fade(S.t, S.L(1) - 0.2))
        NASH(c, S, "angry" if S.t >= S.L(2) else "smug", "fist" if S.t >= S.L(2) else "idle", alpha=fade(S.t, S.L(1)))
    if S.t >= S.L(1):
        pill(c, "TEAM RIZAL", PX, 1250, BLUE, 34, alpha=fade(S.t, S.at(1, 0.2)))
    if S.t >= S.L(2):
        pill(c, "TEAM BONIFACIO", NX, 1250, RED, 34, alpha=fade(S.t, S.at(2, 0.2)))
        text(c, "VS", 540, 1040, MARKER, 90, RED, outline=WHITE, outline_w=10, scale=appear(S.t, S.at(2, 0.3)))


def scene_r1(c, S):
    header(c, S, "ROUND 1", "Ang sandata")
    # Rizal side
    a = fade(S.t, S.L(0))
    RIZAL(c, S, 270, 1180, 1.0, alpha=a)
    book(c, 210, 640, 150, 200, (0.55, 0.12, 0.12), "NOLI", None, rot=-0.08, p=appear(S.t, S.at(0, 0.25)))
    book(c, 360, 660, 150, 200, (0.15, 0.25, 0.5), "EL", "FILI", rot=0.06, p=appear(S.t, S.at(0, 0.4)))
    card(c, 150, 1200, 240, 60, r=12, lw=4, sh=4, alpha=a); text(c, "José Rizal", 270, 1242, HAND, 38, INK, bold=True, alpha=a)
    if S.t >= S.at(0, 0.6): pill(c, "PLUMA", 270, 800, BLUE, 34, alpha=fade(S.t, S.at(0, 0.6)))
    # Bonifacio side
    if S.t >= S.L(1) - 0.1:
        b = fade(S.t, S.L(1) - 0.1)
        BONI(c, S, 810, 1180, 1.0, alpha=b)
        kkk_flag(c, 810, 620, appear(S.t, S.at(1, 0.2)), S.T)
        card(c, 680, 1200, 260, 60, r=12, lw=4, sh=4, alpha=b); text(c, "Andrés Bonifacio", 810, 1242, HAND, 36, INK, bold=True, alpha=b)
        text(c, "1892", 810, 840, MARKER, 70, RED, scale=appear(S.t, S.at(1, 0.6)))


def scene_r2(c, S):
    header(c, S, "ROUND 2", "Ang sakripisyo")
    dim(c, 0.18, (0.6, 0.6, 0.65))
    for i, (name, date, by, x, t0) in enumerate([("JOSÉ RIZAL", "Dis 30, 1896", "sa utos ng mga Espanyol", 290, S.at(0, 0.05)),
                                                 ("ANDRÉS BONIFACIO", "Mayo 10, 1897", "sa utos ng kapwa rebolusyonaryo", 790, S.at(0, 0.5))]):
        p = appear(S.t, t0)
        if p <= 0: continue
        c.save(); pop_at(c, x, 660, p)
        card(c, x - 225, 500, 450, 330, fill=(0.96, 0.95, 0.92), r=24)
        text(c, name, x, 575, MARKER, 44 if i == 0 else 38, INK)
        text(c, date, x, 650, MARKER, 52, RED if i else BLUE)
        lines_ = wrap(c, by, HAND, 38, 380, True)
        for j, l in enumerate(lines_): text(c, l, x, 720 + j * 46, HAND, 38, (0.35, 0.35, 0.35), bold=True)
        candle(c, x - 150, 815, S.T + i); candle(c, x + 150, 815, S.T + i + 1)
        c.restore()
    if S.t >= S.L(1) - 0.3:
        a = fade(S.t, S.L(1) - 0.3)
        PAT(c, S, "sad", "sad", x=330, y=1200, s=0.9, alpha=a)
        NASH(c, S, "sad", "sad", x=750, y=1200, s=0.9, alpha=a)


def scene_r3(c, S):
    header(c, S, "ROUND 3", "Ang twist")
    if S.t < S.L(2):
        text(c, "BAKIT MAS SIKAT SI RIZAL?", 540, 530, MARKER, 60, INK, scale=appear(S.t, S.at(0, 0.02)))
        if S.t >= S.at(0, 0.2):
            q = appear(S.t, S.at(0, 0.2))
            c.save(); pop_at(c, 540, 700, q)
            book(c, 330, 720, 170, 220, (0.85, 0.75, 0.5), "", None, rot=-0.05)
            text(c, "Veneration", 330, 690, HAND, 30, INK, bold=True); text(c, "Without", 330, 725, HAND, 30, INK, bold=True)
            text(c, "Understanding", 330, 760, HAND, 26, INK, bold=True)
            text(c, "Renato Constantino", 680, 660, MARKER, 40, INK)
            text(c, "historian", 680, 710, HAND, 40, GREY, bold=True)
            c.restore()
        if S.t >= S.at(0, 0.55):
            a = fade(S.t, S.at(0, 0.55))
            text(c, "\"Mas gusto raw ng mga Amerikano:\"", 540, 880, HAND, 42, INK, bold=True, alpha=a)
            pill(c, "REPORMA", 360, 960, BLUE, 40, alpha=fade(S.t, S.at(0, 0.7)))
            text(c, ">", 540, 975, MARKER, 70, INK, alpha=fade(S.t, S.at(0, 0.75)))
            pill(c, "REBOLUSYON", 720, 960, RED, 40, alpha=fade(S.t, S.at(0, 0.8)))
        if S.t >= S.L(1) - 0.2:
            PAT(c, S, "shock", "shrug", x=540, y=1240, s=0.75, alpha=fade(S.t, S.L(1) - 0.2))
            text(c, "?!", 680, 1010, MARKER, 90, YELLOW, outline=INK, outline_w=8, scale=appear(S.t, S.L(1)))
        return
    stamp(c, "PINAGTATALUNAN PA", 540, 540, appear(S.t, S.at(2, 0.05)), GREY, 52, rot=-0.06)
    for x, who, t0 in [(300, "rizal", S.at(2, 0.45)), (780, "boni", S.at(2, 0.55))]:
        a = fade(S.t, t0)
        if who == "rizal": RIZAL(c, S, x, 1180, 0.95, pose="idle", alpha=a, prop=None)
        else: BONI(c, S, x, 1180, 0.95, pose="idle", alpha=a, prop=None)
        if a > 0:
            q = appear(S.t, t0 + 0.2)
            c.save(); pop_at(c, x, 720, q)
            c.arc(x, 720, 70, 0, 2 * math.pi); c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
            text(c, "BAYANI", x, 734, MARKER, 34, INK)
            c.move_to(x - 40, 650); c.line_to(x - 20, 600); c.line_to(x + 20, 600); c.line_to(x + 40, 650)
            c.set_source_rgb(*BLUE); c.set_line_width(10); c.stroke()
            c.restore()


def scene_lesson(c, S):
    a = fade(S.t, 0.05)
    RIZAL(c, S, 270, 1180, 1.0, pose="point", alpha=a, prop=None)
    BONI(c, S, 810, 1180, 1.0, pose="fist", alpha=a)
    # Rizal: eye / lightbulb (nagmulat)
    q1 = appear(S.t, S.at(0, 0.05))
    c.save(); pop_at(c, 270, 620, q1)
    c.arc(270, 600, 60, 0, 2 * math.pi); c.set_source_rgb(1, 0.92, 0.4); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    c.rectangle(245, 660, 50, 36); c.set_source_rgb(0.6, 0.6, 0.6); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    for k in range(5):
        ang = -math.pi / 2 + (k - 2) * 0.5
        c.move_to(270 + math.cos(ang) * 78, 600 + math.sin(ang) * 78); c.line_to(270 + math.cos(ang) * 105, 600 + math.sin(ang) * 105)
    c.set_line_width(6); c.stroke(); c.restore()
    pill(c, "NAGMULAT", 270, 760, BLUE, 40, alpha=fade(S.t, S.at(0, 0.15)))
    pill(c, "KUMILOS", 810, 760, RED, 40, alpha=fade(S.t, S.at(0, 0.45)))
    if S.t >= S.at(0, 0.45):
        text(c, "!", 810, 650, MARKER, 150, RED, scale=appear(S.t, S.at(0, 0.45)))
    if S.t >= S.at(0, 0.7):
        heart(c, 540, 900, 60, RED, fill=True)
        text(c, "Kailangan ng bayan", 540, 400, MARKER, 62, INK, scale=appear(S.t, S.at(0, 0.7)))
        text(c, "ang dalawa.", 540, 480, MARKER, 62, INK, scale=appear(S.t, S.at(0, 0.75)))


def scene_ending(c, S):
    tt = S.t
    close = ease_out(tt / 0.6)
    PAT(c, S, "happy", "cheer" if tt > 0.6 else "idle", x=400 - 110 * close, y=1180)
    NASH(c, S, "happy", "cheer" if tt > 0.6 else "idle", x=680 + 110 * close, y=1180)
    ctext(c, [("TEAM RIZAL", BLUE), (" o ", INK)], 540, 330, MARKER, 80, scale=appear(tt, 0.1))
    text(c, "TEAM BONIFACIO?", 540, 440, MARKER, 84, RED, scale=appear(tt, 0.3))
    tb = S.at(0, 0.4)
    if tt >= tb:
        for i, (lab, col, x) in enumerate([("RIZAL", BLUE, 300), ("BONIFACIO", RED, 780)]):
            q = appear(tt, tb + i * 0.2)
            c.save(); pop_at(c, x, 590, q)
            rrect(c, x - 200, 545, 400, 96, 48); c.set_source_rgb(*col); c.fill()
            text(c, lab, x, 610, MARKER, 52, WHITE); c.restore()
        text(c, "Comment mo!", 540, 730, HAND, 62, INK, bold=True, scale=appear(tt, tb + 0.5))
    confetti(c, tt, S.at(0, 0.7), seed=9, n=60)
    text(c, "Happy Bonifacio Day!", 540, 1300, MARKER, 46, RED, alpha=fade(tt, S.at(0, 0.8)))


SCENES = {"HOOK": scene_hook, "ROUND 1": scene_r1, "ROUND 2": scene_r2, "ROUND 3": scene_r3,
          "LESSON": scene_lesson, "ENDING": scene_ending}
