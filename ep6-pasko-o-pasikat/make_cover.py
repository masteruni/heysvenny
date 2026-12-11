"""TikTok cover for Ep 6: Pasko o Pasikat."""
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
R.lights(c, 0.0, 300)
text(c, "SETYEMBRE PA LANG...", 540, 560, MARKER, 78, INK)
text(c, "PASKO", 540, 760, MARKER, 190, R.XGREEN, outline=None)
text(c, "NA?!", 540, 940, MARKER, 190, RED)
R.parol(c, 790, 1180, 120, t=0.0)
R.speaker(c, 260, 1430, 0.0)
figure(c, 470, 1560, s=1.05, body=RED, kind="nash", expr="happy", pose="cheer", talk=0.8, t=0.0)
pill(c, "BER MONTHS NA!", 470, 1090, RED, 40)
surf.write_to_png("cover_ep6.png")
Image.open("cover_ep6.png").convert("RGB").save("cover_ep6.jpg", quality=92)
