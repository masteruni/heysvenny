"""TikTok cover for Ep 7: Alam mo ba? Pilipinas edition."""
import sys, os
sys.argv = ["render.py", "none"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R
import engine as E
from engine import *
import cairo
from PIL import Image

E.set_canvas(1080, 1920)
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1080, 1920)
c = cairo.Context(surf)
paint_bg(c)
text(c, "ALAM MO BA?", 540, 370, MARKER, 90, YELLOW, outline=INK, outline_w=10, rot=-0.03)
text(c, "7,107", 540, 640, MARKER, 190, INK)
cross(c, 540, 580, 95)
text(c, "MALI PALA?!", 540, 830, MARKER, 125, RED)
R.islands(c, 330, 1260, 0.85)
figure(c, 790, 1560, s=1.05, body=RED, kind="nash", expr="shock", pose="shrug", t=0.0)
text(c, "HA?!", 820, 1090, MARKER, 110, RED, outline=WHITE, outline_w=10, rot=0.08)
surf.write_to_png("cover_ep7.png")
Image.open("cover_ep7.png").convert("RGB").save("cover_ep7.jpg", quality=92)
