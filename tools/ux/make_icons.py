"""Draws every Paksh icon from one picture: the wordmark the owner supplied (1 Jan 2027).

    py tools/ux/make_icons.py PICTURE.jpg      writes static/favicon.ico, favicon.png, apple-touch-icon.png and static/icons/

The wordmark is never redrawn, only cut close and centred. Run it again only if the owner supplies another picture.
"""
import sys
from pathlib import Path
from PIL import Image, ImageOps

OUT = Path(__file__).resolve().parents[2] / "static"
INK, PAPER = (20, 18, 31), (255, 255, 255)


def main(src):
    g = Image.open(src).convert("L")
    box = ImageOps.invert(g).point(lambda v: 255 if v > 60 else 0).getbbox()
    word = ImageOps.invert(g.crop(box))                     # how much ink there is at each point
    word = word.point(lambda v: min(255, int(v * 255 / 236)))

    def icon(px, share):
        """`share`: how much of the width the word takes."""
        w = max(1, round(px * share)); h = max(1, round(w * word.height / word.width))
        im = Image.new("RGB", (px, px), PAPER)
        im.paste(Image.new("RGB", (w, h), INK), ((px - w) // 2, (px - h) // 2), word.resize((w, h), Image.LANCZOS))
        return im
    (OUT / "icons").mkdir(exist_ok=True)
    icon(192, .94).save(OUT / "favicon.png", optimize=True)
    icon(180, .82).save(OUT / "apple-touch-icon.png", optimize=True)
    # favicon.ico and favicon.svg are the compact P (UX-005): a whole word cannot be read at 16 pixels. Not made here any more
    for px in (192, 512):
        icon(px, .86).save(OUT / "icons" / ("paksh-%d.png" % px), optimize=True)
        icon(px, .72).save(OUT / "icons" / ("paksh-%d-maskable.png" % px), optimize=True)      # inside the safe circle of round icons


if __name__ == "__main__":
    main(sys.argv[1])
