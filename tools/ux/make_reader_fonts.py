"""Make the reader fonts from the approved design's files: py tools/ux/make_reader_fonts.py DESIGN_FONT_FOLDER
Only the weights and widths the two views use are kept. A new version of a file needs a new number in its name:
/static/fonts is cached by browsers for a year. All fonts: SIL Open Font License 1.1, texts in static/ui/licences."""
import io
import os
import sys
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

SRC, OUT = sys.argv[1], "static/fonts/"
UI = "हिन्दीपक्ष₹"          # the Hindi an English page always shows: the language button and the footer line, plus the rupee sign
# Hindi files give only Devanagari (the unicode-range in shared.css); Latin letters always come from the view's own typeface.
DEVA = [*range(0x900, 0x980), *range(0x1CD0, 0x1D00), *range(0xA8E0, 0xA900), 0x200B, 0x200C, 0x200D, 0x20B9, 0x25CC, 0x20]
JOBS = [("schibsted", {"wght": (400, 800)}, None, "focus"), ("bricolage", {"wght": (400, 800)}, None, "wall"),
        ("anekd", {"wght": (400, 800), "wdth": (75, 100)}, None, "hindi"), ("anekd", {"wght": (400, 800), "wdth": 100}, None, "hindi-normal"), ("anekd", {"wght": (400, 800), "wdth": (75, 100)}, UI, "hindi-ui"),
        ("atkinson", {"wght": (400, 700)}, None, "clear"), ("serif4", {"wght": (400, 700)}, None, "serif"),
        ("notod", {"wght": (400, 700)}, None, "hindi-clear"), ("notosd", {"wght": (400, 700)}, None, "hindi-serif")]
for name, axes, text, out in JOBS:
    f = instancer.instantiateVariableFont(TTFont("%s/%s.woff2" % (SRC, name)), axes)
    b = io.BytesIO()          # saved and opened again: the subsetter needs a settled file
    f.flavor = None
    f.save(b)
    b.seek(0)
    f = TTFont(b)
    o = subset.Options(flavor="woff2", hinting=False, drop_tables=["DSIG"], name_IDs=[0, 1, 2, 3, 4, 5, 6, 13, 14])
    s = subset.Subsetter(o)
    s.populate(text=text) if text else s.populate(unicodes=DEVA if out.startswith("hindi") else list(f.getBestCmap()))
    s.subset(f)
    f.flavor = "woff2"
    p = "%spk-%s-1.woff2" % (OUT, out)
    f.save(p)
    print(p, os.path.getsize(p))
