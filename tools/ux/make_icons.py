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
    sizes = [16, 32, 48]
    icon(48, .98).save(OUT / "favicon.ico", sizes=[(s, s) for s in sizes], append_images=[icon(s, 1.0) for s in (16, 32)])
    for px in (192, 512):
        icon(px, .86).save(OUT / "icons" / ("paksh-%d.png" % px), optimize=True)
        icon(px, .72).save(OUT / "icons" / ("paksh-%d-maskable.png" % px), optimize=True)      # inside the safe circle of round icons


if __name__ == "__main__":
    main(sys.argv[1])
