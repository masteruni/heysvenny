"""Drawing primitives in the 'heysvenny' notebook-doodle style (Cairo)."""
import math, random
import cairo

W, H = 1920, 1080


def set_canvas(w, h):
    """Switch canvas size (e.g. 1080x1920 for TikTok). Call before drawing anything."""
    global W, H, _bg
    W, H = w, h
    _bg = None

# palette (sampled from the original video)
PAPER = (0.965, 0.949, 0.910)
RULE = (0.80, 0.79, 0.76)
MARGIN = (0.85, 0.62, 0.64)
INK = (0.075, 0.075, 0.075)
BLUE = (0.122, 0.302, 0.816)
RED = (0.816, 0.141, 0.204)
YELLOW = (0.886, 0.675, 0.145)
GREEN = (0.16, 0.58, 0.30)
GREY = (0.55, 0.55, 0.55)
WHITE = (1, 1, 1)

MARKER = "Permanent Marker"
HAND = "Kalam"
SANS = "Poppins"


def hexc(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(x):
    x = clamp(x); return 1 - (1 - x) ** 3


def ease_in_out(x):
    x = clamp(x); return 3 * x * x - 2 * x * x * x


def back_out(x):
    x = clamp(x); c1 = 1.9; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def appear(t, start, dur=0.35):
    """0..1 pop-in progress (with overshoot) for an element appearing at `start`."""
    if t < start: return 0.0
    return back_out((t - start) / dur)


def fade(t, start, dur=0.3):
    return ease_out((t - start) / dur) if t >= start else 0.0


# ---------------------------------------------------------------- background
_bg = None


def background():
    global _bg
    if _bg is not None: return _bg
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(s)
    c.set_source_rgb(*PAPER); c.paint()
    c.set_line_width(2)
    c.set_source_rgba(*RULE, 0.75)
    y = 70
    while y < H:
        c.move_to(0, y); c.line_to(W, y); c.stroke(); y += 56
    c.set_source_rgba(*MARGIN, 0.85); c.set_line_width(2.5)
    c.move_to(150, 0); c.line_to(150, H); c.stroke()
    # soft vignette
    g = cairo.RadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, H * 1.05)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0.25, 0.2, 0.1, 0.22)
    c.set_source(g); c.paint()
    _bg = s
    return s


def paint_bg(c):
    c.set_source_surface(background(), 0, 0); c.paint()


# ---------------------------------------------------------------- text
def font(c, family, size, bold=False, italic=False):
    c.select_font_face(family, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                       cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def text_w(c, s):
    return c.text_extents(s).x_advance


def text(c, s, x, y, family=MARKER, size=60, color=INK, align="center", bold=False, italic=False,
         outline=None, outline_w=8, alpha=1.0, rot=0.0, scale=1.0):
    """Draw text with its baseline-centre at (x, y)."""
    if scale <= 0.001 or alpha <= 0: return 0
    c.save()
    c.translate(x, y); c.rotate(rot); c.scale(scale, scale)
    font(c, family, size, bold, italic)
    ext = c.text_extents(s)
    w = ext.x_advance
    dx = {"center": -w / 2, "left": 0, "right": -w}[align]
    c.move_to(dx, 0)
    c.text_path(s)
    if outline:
        c.set_source_rgba(*outline, alpha); c.set_line_width(outline_w); c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.stroke_preserve()
    c.set_source_rgba(*color, alpha); c.fill()
    c.restore()
    return w * scale


def ctext(c, parts, cx, y, family=MARKER, size=60, gap=0.0, scale=1.0, alpha=1.0, outline=None, bold=False):
    """Multi-colour text on one line, centred at cx. parts = [(str, color), ...]"""
    font(c, family, size, bold)
    ws = [text_w(c, s) for s, _ in parts]
    tot = sum(ws) + gap * (len(parts) - 1)
    if scale <= 0.001: return tot
    c.save(); c.translate(cx, y); c.scale(scale, scale); c.translate(-cx, -y)
    x = cx - tot / 2
    for (s, col), w in zip(parts, ws):
        text(c, s, x, y, family, size, col, align="left", alpha=alpha, outline=outline, bold=bold)
        x += w + gap
    c.restore()
    return tot


def dim(c, a, color=None):
    """Wash the whole frame with paper colour (to focus on a lesson card)."""
    if a <= 0: return
    c.save(); c.set_source_rgba(*(color or PAPER), a); c.paint(); c.restore()


def mark(c, x, y, ok, s=26):
    """Drawn check (ok=True) or cross mark centred at (x, y)."""
    if ok: check(c, x, y, s * 1.6, GREEN, 8)
    else: cross(c, x, y, s * 0.7, RED, 8)


def wrap(c, s, family, size, maxw, bold=False):
    font(c, family, size, bold)
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_w(c, t) > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur: lines.append(cur)
    return lines


def text_block(c, s, x, y, maxw, family=HAND, size=44, color=INK, lh=1.25, align="center", bold=False, alpha=1):
    ls = wrap(c, s, family, size, maxw, bold)
    for i, l in enumerate(ls):
        text(c, l, x, y + i * size * lh, family, size, color, align, bold=bold, alpha=alpha)
    return len(ls) * size * lh


# ---------------------------------------------------------------- shapes
def rrect(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    c.close_path()


def card(c, x, y, w, h, fill=WHITE, stroke=INK, shadow=(0.6, 0.6, 0.6), r=22, lw=5, sh=8, alpha=1):
    if shadow:
        rrect(c, x + sh, y + sh, w, h, r); c.set_source_rgba(*shadow, 0.55 * alpha); c.fill()
    rrect(c, x, y, w, h, r); c.set_source_rgba(*fill, alpha); c.fill_preserve()
    if stroke:
        c.set_source_rgba(*stroke, alpha); c.set_line_width(lw); c.stroke()
    else:
        c.new_path()


def pop_at(c, cx, cy, p):
    """Scale the context around (cx, cy) by pop progress p."""
    c.translate(cx, cy); c.scale(max(p, 0.001), max(p, 0.001)); c.translate(-cx, -cy)


def round_box(c, label, cx, cy, p, rot=-0.03, size=92):
    """Black rounded box with yellow offset shadow, white marker text (ROUND 1 style)."""
    if p <= 0: return
    c.save(); pop_at(c, cx, cy, p); c.translate(cx, cy); c.rotate(rot)
    font(c, MARKER, size)
    w = text_w(c, label) + 90; h = size * 1.45
    rrect(c, -w / 2 + 12, -h / 2 + 12, w, h, 18); c.set_source_rgb(*YELLOW); c.fill()
    rrect(c, -w / 2, -h / 2, w, h, 18); c.set_source_rgb(*INK); c.fill()
    text(c, label, 0, size * 0.36, MARKER, size, WHITE)
    c.restore()


def banner(c, label, cx, cy, p, fill=RED, shadow=BLUE, size=110, rot=-0.06, color=WHITE):
    if p <= 0: return
    c.save(); pop_at(c, cx, cy, p); c.translate(cx, cy); c.rotate(rot)
    font(c, MARKER, size)
    w = text_w(c, label) + 100; h = size * 1.5
    rrect(c, -w / 2 + 14, -h / 2 + 14, w, h, 22); c.set_source_rgb(*shadow); c.fill()
    rrect(c, -w / 2, -h / 2, w, h, 22); c.set_source_rgb(*fill); c.fill_preserve()
    c.set_source_rgb(*INK); c.set_line_width(6); c.stroke()
    text(c, label, 0, size * 0.36, MARKER, size, color)
    c.restore()


def pill(c, label, cx, cy, fill, size=26, color=WHITE, alpha=1):
    font(c, SANS, size, bold=True)
    w = text_w(c, label) + size * 1.2; h = size * 1.55
    rrect(c, cx - w / 2, cy - h / 2, w, h, h / 2.6); c.set_source_rgba(*fill, alpha); c.fill()
    text(c, label, cx, cy + size * 0.36, SANS, size, color, bold=True, alpha=alpha)


def check(c, x, y, s, color=GREEN, lw=7, p=1.0):
    c.save(); c.set_source_rgb(*color); c.set_line_width(lw); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    pts = [(x - s * 0.45, y), (x - s * 0.1, y + s * 0.35), (x + s * 0.5, y - s * 0.4)]
    # partial draw
    seg1 = clamp(p * 2); seg2 = clamp(p * 2 - 1)
    c.move_to(*pts[0]); c.line_to(pts[0][0] + (pts[1][0] - pts[0][0]) * seg1, pts[0][1] + (pts[1][1] - pts[0][1]) * seg1)
    if seg2 > 0: c.line_to(pts[1][0] + (pts[2][0] - pts[1][0]) * seg2, pts[1][1] + (pts[2][1] - pts[1][1]) * seg2)
    c.stroke(); c.restore()


def cross(c, x, y, s, color=RED, lw=8):
    c.save(); c.set_source_rgb(*color); c.set_line_width(lw); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(x - s, y - s); c.line_to(x + s, y + s); c.move_to(x + s, y - s); c.line_to(x - s, y + s); c.stroke()
    c.restore()


def heart(c, x, y, s, color=RED, fill=False, lw=5):
    c.save(); c.translate(x, y); c.scale(s / 50, s / 50)
    c.move_to(0, 18)
    c.curve_to(-50, -12, -28, -48, 0, -24)
    c.curve_to(28, -48, 50, -12, 0, 18)
    c.close_path()
    c.restore()
    c.set_source_rgb(*color)
    if fill: c.fill()
    else: c.set_line_width(lw); c.stroke()


def ph_flag(c, x, y, w, wave=0.0):
    """Philippine flag with its top-left corner at (x, y)."""
    h = w * 0.5
    c.save(); c.translate(x, y)
    c.rectangle(0, 0, w, h / 2); c.set_source_rgb(*BLUE); c.fill()
    c.rectangle(0, h / 2, w, h / 2); c.set_source_rgb(*RED); c.fill()
    c.move_to(0, 0); c.line_to(h * 0.866, h / 2); c.line_to(0, h); c.close_path(); c.set_source_rgb(1, 1, 1); c.fill()
    c.arc(h * 0.3, h / 2, h * 0.11, 0, 2 * math.pi); c.set_source_rgb(*YELLOW); c.fill()
    for (sx, sy) in [(h * 0.08, h * 0.12), (h * 0.08, h * 0.88), (h * 0.7, h / 2)]:
        c.arc(sx, sy, h * 0.04, 0, 2 * math.pi); c.fill()
    c.rectangle(0, 0, w, h); c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()
    c.restore()


def sun(c, x, y, r, color=YELLOW, t=0):
    c.save(); c.translate(x, y); c.rotate(t * 0.3)
    c.set_source_rgb(*color); c.set_line_width(r * 0.12); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(8):
        a = i * math.pi / 4
        c.move_to(math.cos(a) * r * 1.25, math.sin(a) * r * 1.25); c.line_to(math.cos(a) * r * 1.7, math.sin(a) * r * 1.7)
    c.stroke()
    c.arc(0, 0, r, 0, 2 * math.pi); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    c.restore()


def confetti(c, t, t0, seed=3, n=90):
    if t < t0: return
    rnd = random.Random(seed)
    cols = [BLUE, RED, YELLOW, WHITE]
    for i in range(n):
        x0 = rnd.uniform(0, W); vy = rnd.uniform(220, 420); sway = rnd.uniform(20, 60); ph = rnd.uniform(0, 6)
        delay = rnd.uniform(0, 1.2)
        tt = t - t0 - delay
        if tt < 0: continue
        y = -40 + vy * tt
        if y > H + 40: continue
        x = x0 + math.sin(tt * 3 + ph) * sway
        c.save(); c.translate(x, y); c.rotate(tt * 4 + ph)
        c.rectangle(-9, -5, 18, 10); col = cols[i % 4]
        c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(1.5); c.stroke()
        c.restore()


def speech_bubble(c, s, x, y, maxw=420, size=40, tail=(0, 1), p=1.0, color=INK, fill=WHITE, family=HAND):
    """Bubble centred at (x, y); tail points toward (x+tail[0]*.., y+...)"""
    if p <= 0: return
    c.save(); pop_at(c, x, y, p)
    lines = wrap(c, s, family, size, maxw, bold=True)
    font(c, family, size, True)
    w = max(text_w(c, l) for l in lines) + 60; h = len(lines) * size * 1.2 + 40
    bx, by = x - w / 2, y - h / 2
    rrect(c, bx, by, w, h, 26)
    c.set_source_rgb(*fill); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4.5); c.stroke()
    tx, ty = tail
    if tx or ty:
        ax = x + tx * w * 0.25; ay = y + (h / 2 if ty > 0 else -h / 2) * (1 if ty else 0)
        c.move_to(ax - 18, ay - 3 * (1 if ty > 0 else -1)); c.line_to(ax + tx * 60, ay + ty * 50); c.line_to(ax + 18, ay - 3 * (1 if ty > 0 else -1))
        c.set_source_rgb(*fill); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4.5); c.stroke()
        c.move_to(ax - 16, ay - 3 * (1 if ty > 0 else -1)); c.line_to(ax + 16, ay - 3 * (1 if ty > 0 else -1))
        c.set_source_rgb(*fill); c.set_line_width(7); c.stroke()
    for i, l in enumerate(lines):
        text(c, l, x, by + 20 + size * 0.95 + i * size * 1.2, family, size, color, bold=True)
    c.restore()


# ---------------------------------------------------------------- stick figures
POSES = {
    #        right arm (upper, lower)  left arm (upper, lower)  angles in degrees from straight down, + = outward
    "idle": ((22, 8), (22, 8)),
    "wave": ((150, 170), (22, 8)),
    "cheer": ((150, 165), (150, 165)),
    "point": ((80, 90), (22, 8)),
    "hips": ((40, -60), (40, -60)),
    "phone": ((40, 150), (22, 8)),
    "shrug": ((60, 130), (60, 130)),
    "sad": ((8, 2), (8, 2)),
    "hold": ((60, 100), (22, 8)),
    "clap": ((50, 160), (50, 160)),
    "think": ((30, 155), (22, 8)),
    "flag": ((120, 150), (22, 8)),
    "flagL": ((22, 8), (120, 150)),
    "fist": ((150, 180), (22, 8)),
}


def _arm(c, sx, sy, side, a1, a2, L):
    r1 = math.radians(a1); r2 = math.radians(a2)
    ex = sx + side * math.sin(r1) * L; ey = sy + math.cos(r1) * L
    hx = ex + side * math.sin(r2) * L; hy = ey + math.cos(r2) * L
    c.move_to(sx, sy); c.line_to(ex, ey); c.line_to(hx, hy)
    return hx, hy


def lerp_pose(p1, p2, k):
    a, b = POSES[p1], POSES[p2]
    return tuple(tuple(a[i][j] + (b[i][j] - a[i][j]) * k for j in range(2)) for i in range(2))


def figure(c, x, y, s=1.0, body=BLUE, kind="pat", expr="smile", pose="idle", talk=0.0, t=0.0,
           facing=1, pose_from=None, pose_k=1.0, alpha=1.0, label=None, bob=True, crown=False, sweat=False,
           hat=None, prop=None):
    """Draw a stick figure standing with feet at (x, y). Returns dict with hand positions."""
    c.save()
    c.push_group()
    c.translate(x, y); c.scale(s, s)
    by = -math.sin(t * 2.2) * 3 if bob else 0
    # ground shadow
    c.save(); c.scale(1, 0.18); c.arc(0, 0, 70, 0, 2 * math.pi); c.restore()
    c.set_source_rgba(0, 0, 0, 0.10); c.fill()
    hip = -130 + by; neck = -270 + by; head_c = neck - 52; R = 52
    lw = 7
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    # legs
    c.set_source_rgb(*INK); c.set_line_width(lw)
    c.move_to(-34, 0); c.line_to(0, hip); c.line_to(34, 0); c.stroke()
    # body
    c.set_source_rgb(*body); c.set_line_width(lw + 1)
    c.move_to(0, neck); c.line_to(0, hip); c.stroke()
    # arms
    pose_v = lerp_pose(pose_from, pose, ease_in_out(pose_k)) if pose_from else POSES[pose]
    c.set_source_rgb(*INK); c.set_line_width(lw)
    sh_y = neck + 22
    hands = {}
    # "right" arm = screen side given by facing
    hands["front"] = _arm(c, 0, sh_y, facing, *pose_v[0], 62)
    hands["back"] = _arm(c, 0, sh_y, -facing, *pose_v[1], 62)
    c.stroke()
    # head
    c.arc(0, head_c, R, 0, 2 * math.pi)
    c.set_source_rgb(1, 1, 1); c.fill_preserve()
    c.set_source_rgb(*INK); c.set_line_width(6); c.stroke()
    _face(c, 0, head_c, R, kind, expr, talk, facing, t)
    if kind == "pat":
        # blue cap: dome + brim
        c.save()
        c.arc(0, head_c - 2, R + 3, math.pi * 1.02, math.pi * 1.98)
        c.close_path()
        c.set_source_rgb(*BLUE); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
        c.move_to(facing * 10, head_c - 6); c.line_to(facing * (R + 42), head_c - 6)
        c.set_line_width(10); c.set_source_rgb(*INK); c.stroke()
        c.restore()
    elif kind == "nash":
        # red headband with tails
        c.save()
        c.arc(0, head_c, R, math.pi * 1.12, math.pi * 1.88)
        c.set_source_rgb(*RED); c.set_line_width(13); c.stroke()
        tx = -facing * (R - 4); ty = head_c - 24
        c.set_line_width(9)
        c.move_to(tx, ty); c.curve_to(tx - facing * 25, ty - 18, tx - facing * 40, ty - 4 + math.sin(t * 6) * 5, tx - facing * 62, ty - 14 + math.sin(t * 6) * 8)
        c.move_to(tx, ty); c.curve_to(tx - facing * 25, ty + 2, tx - facing * 40, ty + 12 + math.sin(t * 6 + 1) * 5, tx - facing * 58, ty + 8 + math.sin(t * 6 + 1) * 8)
        c.stroke()
        c.restore()
    elif kind == "dipo":
        # round glasses + graduation cap with tassel
        c.save(); c.set_source_rgb(*INK); c.set_line_width(4)
        for ex in (-18, 18):
            c.arc(ex + facing * 6, head_c - 8, 15, 0, 2 * math.pi); c.stroke()
        c.move_to(-3 + facing * 6, head_c - 8); c.line_to(3 + facing * 6, head_c - 8); c.stroke()
        top = head_c - R + 6
        c.rectangle(-34, top - 20, 68, 22); c.fill()
        c.move_to(-72, top - 22); c.line_to(0, top - 44); c.line_to(72, top - 22); c.line_to(0, top - 2); c.close_path(); c.fill()
        sw = math.sin(t * 3) * 4
        c.set_source_rgb(*YELLOW); c.set_line_width(4)
        c.move_to(0, top - 24); c.line_to(52, top - 18); c.line_to(54 + sw, top + 22); c.stroke()
        c.arc(54 + sw, top + 26, 6, 0, 2 * math.pi); c.fill()
        c.restore()
    elif kind == "kart":
        # towel (bimpo) over the shoulder
        c.save()
        c.move_to(-facing * 6, neck + 2); c.curve_to(-facing * 30, neck + 6, -facing * 38, neck + 40, -facing * 34, neck + 92)
        c.line_to(-facing * 14, neck + 92); c.curve_to(-facing * 18, neck + 44, -facing * 10, neck + 22, facing * 14, neck + 10)
        c.close_path()
        c.set_source_rgb(0.98, 0.95, 0.85); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(3.5); c.stroke()
        c.set_source_rgb(0.85, 0.45, 0.35); c.set_line_width(3)
        c.move_to(-facing * 36, neck + 80); c.line_to(-facing * 14, neck + 80); c.stroke()
        c.restore()
    elif kind == "kapit":
        # PH-flag face paint on the cheek + backwards cap
        c.save()
        cx, cy = -facing * 26, head_c + 14
        c.rectangle(cx - 12, cy - 8, 24, 8); c.set_source_rgb(*BLUE); c.fill()
        c.rectangle(cx - 12, cy, 24, 8); c.set_source_rgb(*RED); c.fill()
        c.move_to(cx - 12, cy - 8); c.line_to(cx - 2, cy); c.line_to(cx - 12, cy + 8); c.close_path(); c.set_source_rgb(1, 1, 1); c.fill()
        c.arc(0, head_c - 4, R + 3, math.pi * 1.02, math.pi * 1.98); c.close_path()
        c.set_source_rgb(1.0, 0.55, 0.1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
        c.move_to(-facing * 8, head_c - 8); c.line_to(-facing * (R + 34), head_c - 8)
        c.set_line_width(10); c.stroke()
        c.restore()
    elif kind == "star":
        # celebrity: big sunglasses + gold star
        c.save()
        rrect(c, -44 + facing * 6, head_c - 22, 40, 26, 9); c.set_source_rgb(*INK); c.fill()
        rrect(c, 6 + facing * 6, head_c - 22, 40, 26, 9); c.fill()
        c.translate(facing * 40, head_c - R - 28); c.rotate(0.2)
        c.move_to(0, -24)
        for k in range(1, 10):
            r = 24 if k % 2 == 0 else 10
            a = -math.pi / 2 + k * math.pi / 5
            c.line_to(math.cos(a) * r, math.sin(a) * r)
        c.close_path(); c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()
        c.restore()
    elif kind == "lola":
        c.save()
        c.arc(0, head_c - R + 4, R * 0.98, math.pi * 1.05, math.pi * 1.95); c.set_source_rgb(0.75, 0.75, 0.75); c.set_line_width(14); c.stroke()
        c.arc(-facing * 10, head_c - R - 12, 18, 0, 2 * math.pi); c.set_source_rgb(0.75, 0.75, 0.75); c.fill_preserve()
        c.set_source_rgb(*INK); c.set_line_width(3); c.stroke()
        c.restore()
    elif kind == "rizal":
        c.save()
        c.rectangle(-R * 0.7, head_c - R - 26, R * 1.4, 34); c.set_source_rgb(*INK); c.fill()
        c.arc(0, head_c - R - 22, R * 0.7, math.pi, 2 * math.pi); c.fill()
        c.move_to(-R - 12, head_c - R + 8); c.line_to(R + 12, head_c - R + 8); c.set_line_width(9); c.stroke()
        c.restore()
    elif kind == "boni":
        c.save()
        c.arc(0, head_c, R, math.pi * 1.1, math.pi * 1.9); c.set_source_rgb(*RED); c.set_line_width(12); c.stroke()
        c.restore()
    if crown:
        c.save(); c.translate(0, head_c - R - 30)
        c.move_to(-40, 20); c.line_to(-46, -24); c.line_to(-20, 0); c.line_to(0, -32); c.line_to(20, 0); c.line_to(46, -24); c.line_to(40, 20); c.close_path()
        c.set_source_rgb(*YELLOW); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke(); c.restore()
    if sweat:
        c.save(); c.translate(-facing * (R + 10), head_c - 20 + (t * 40) % 30)
        c.move_to(0, -16); c.curve_to(10, 0, 8, 12, 0, 12); c.curve_to(-8, 12, -10, 0, 0, -16)
        c.set_source_rgb(0.45, 0.7, 0.95); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(2.5); c.stroke(); c.restore()
    # props in front hand
    hx, hy = hands["front"]
    if prop == "phone":
        c.save(); c.translate(hx, hy - 10); c.rotate(facing * 0.15)
        rrect(c, -20, -38, 40, 70, 8); c.set_source_rgb(*INK); c.fill()
        rrect(c, -15, -32, 30, 56, 4); c.set_source_rgb(0.55, 0.75, 1); c.fill(); c.restore()
    elif prop == "flag":
        c.save(); c.set_source_rgb(0.45, 0.3, 0.15); c.set_line_width(6)
        c.move_to(hx, hy + 60); c.line_to(hx, hy - 120); c.stroke()
        ph_flag(c, hx if facing > 0 else hx - 110, hy - 120 + math.sin(t * 3) * 2, 110)
        c.restore()
    elif prop == "megaphone":
        c.save(); c.translate(hx, hy); c.rotate(-0.1 * facing)
        c.move_to(0, -12); c.line_to(facing * 70, -36); c.line_to(facing * 70, 36); c.line_to(0, 12); c.close_path()
        c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke(); c.restore()
    elif prop == "broom":
        c.save(); c.set_source_rgb(0.45, 0.3, 0.15); c.set_line_width(6)
        c.move_to(hx, hy - 70); c.line_to(hx + facing * 20, hy + 110); c.stroke()
        c.move_to(hx + facing * 20, hy + 110)
        for d in (-22, -11, 0, 11, 22):
            c.move_to(hx + facing * 20, hy + 110); c.line_to(hx + facing * 20 + d, hy + 150)
        c.set_source_rgb(0.85, 0.65, 0.2); c.set_line_width(5); c.stroke(); c.restore()
    elif prop == "glass":
        c.save(); c.set_source_rgb(*INK); c.set_line_width(6)
        c.move_to(hx, hy); c.line_to(hx + facing * 30, hy - 30); c.stroke()
        c.arc(hx + facing * 50, hy - 50, 28, 0, 2 * math.pi); c.set_source_rgba(0.7, 0.85, 1, 0.6); c.fill_preserve()
        c.set_source_rgb(*INK); c.set_line_width(6); c.stroke(); c.restore()
    elif prop == "bolo":
        c.save(); c.set_source_rgb(0.7, 0.7, 0.72); c.move_to(hx - 6, hy); c.line_to(hx - 10, hy - 110); c.line_to(hx + 12, hy - 90); c.line_to(hx + 6, hy)
        c.close_path(); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(3); c.stroke(); c.restore()
    elif prop == "book":
        c.save(); c.translate(hx, hy - 20)
        c.rectangle(-34, -44, 68, 88); c.set_source_rgb(0.55, 0.15, 0.15); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke(); c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(alpha)
    c.restore()
    return {k: (x + v[0] * s, y + v[1] * s) for k, v in hands.items()} | {"head": (x, y + (head_c) * s)}


def _face(c, x, y, R, kind, expr, talk, facing, t):
    c.save(); c.translate(x + facing * 6, y)
    c.set_source_rgb(*INK)
    shades = kind == "nash"
    # eyes / brows
    if shades:
        rrect(c, -40, -18, 36, 22, 7); c.fill(); rrect(c, 4, -18, 36, 22, 7); c.fill()
        c.set_line_width(5); c.move_to(-6, -10); c.line_to(6, -10); c.stroke()
    else:
        blink = (t % 3.7) < 0.12
        if expr in ("happy", "laugh") and not talk:
            c.set_line_width(5)
            c.arc(-18, -8, 9, math.pi * 1.1, math.pi * 1.9); c.stroke(); c.new_path()
            c.arc(18, -8, 9, math.pi * 1.1, math.pi * 1.9); c.stroke(); c.new_path()
        elif blink:
            c.set_line_width(5); c.move_to(-25, -8); c.line_to(-11, -8); c.move_to(11, -8); c.line_to(25, -8); c.stroke()
        else:
            c.arc(-18, -8, 6.5, 0, 2 * math.pi); c.fill(); c.arc(18, -8, 6.5, 0, 2 * math.pi); c.fill()
    c.set_line_width(5)
    if expr == "angry":
        c.move_to(-40, -34); c.line_to(-8, -24); c.move_to(40, -34); c.line_to(8, -24); c.stroke()
    elif expr in ("sad", "worried", "nervous"):
        c.move_to(-36, -24); c.line_to(-10, -32); c.move_to(36, -24); c.line_to(10, -32); c.stroke()
    elif expr == "shock":
        c.move_to(-34, -36); c.line_to(-12, -40); c.move_to(34, -36); c.line_to(12, -40); c.stroke()
    # mouth
    my = 20
    if talk > 0.05:
        op = 4 + talk * 20
        c.save(); c.translate(0, my); c.scale(1, op / 16)
        c.arc(0, 0, 16, 0, 2 * math.pi); c.restore()
        c.set_source_rgb(0.35, 0.05, 0.05); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
    elif expr in ("happy", "laugh", "cheer"):
        c.move_to(-22, my - 6); c.curve_to(-14, my + 24, 14, my + 24, 22, my - 6); c.close_path()
        c.set_source_rgb(0.35, 0.05, 0.05); c.fill_preserve(); c.set_source_rgb(*INK); c.stroke()
    elif expr in ("sad", "worried"):
        c.move_to(-16, my + 10); c.curve_to(-8, my - 4, 8, my - 4, 16, my + 10); c.stroke()
    elif expr == "angry":
        c.move_to(-18, my + 8); c.curve_to(-8, my - 2, 8, my - 2, 18, my + 8); c.stroke()
    elif expr == "shock":
        c.arc(0, my + 4, 11, 0, 2 * math.pi); c.stroke()
    elif expr == "nervous":
        c.move_to(-18, my + 4)
        for i in range(6): c.line_to(-18 + (i + 1) * 6, my + (0 if i % 2 else 8))
        c.stroke()
    elif expr == "smug":
        c.move_to(-14, my + 2); c.curve_to(-4, my + 10, 10, my + 8, 18, my - 4); c.stroke()
    else:  # smile
        c.move_to(-18, my); c.curve_to(-8, my + 12, 8, my + 12, 18, my); c.stroke()
    c.restore()


def mini(c, x, y, s=0.45, body=GREY, expr="smile", pose="idle", t=0, alpha=1, kind="plain"):
    return figure(c, x, y, s, body=body, kind=kind, expr=expr, pose=pose, t=t, alpha=alpha, bob=False)
