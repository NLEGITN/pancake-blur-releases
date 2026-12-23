import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import subprocess, ocr
T = {"a-s0": "You want to save Outworld lives? Surrender.", "b-s1": "And subject them to your tyranny?", "c-l": "OMNI-MAN", "d-l": "LIU KANG", "e-r": "BOLQUSH PRINCESS", "f-w": "GHOSTFACE WINS",
     "g-s0": "I want no part of what you're building.", "h": "", "i-l": "NOOB SAIBOT"}
def make():
    d = ocr.folder()
    for i, (n, t) in enumerate(T.items()):
        im = Image.effect_noise((2300 if "-s" in n else 1500, 130), 40).point(lambda v: min(255, v + 70))
        ImageDraw.Draw(im).text((60, 22), t, fill=20, font=ImageFont.truetype("arialbd.ttf" if i % 2 else "arial.ttf", 74))
        im.filter(ImageFilter.GaussianBlur(1.5)).save(os.path.join(d, n + ".png"))
    return d
t = time.time(); r = ocr.read(make()); dt = time.time() - t
print("::notice::%.1fs %s" % (dt, json.dumps(r)))
if not r:
    d = make()
    p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", "-"], input=ocr.SCRIPT.encode() + b"\n\n", stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, PANCAKE_OCR_DIR=d), timeout=100)
    print("::notice::rc %s OUT %s ERR %s" % (p.returncode, p.stdout[-600:], p.stderr[-1500:]))
