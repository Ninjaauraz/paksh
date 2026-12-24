"""
hindi_text.py - repair Hindi text that the writing step garbled, at export time only. The database is not changed.

The AI providers sometimes leave a word half in another script ("सैनofi") or join an English word to the Hindi word
before it ("कोAging"). Latin letters on their own are normal in Hindi news (CEC, ESPN, GaN) and are never touched.

Three steps, in order:
  1. hindi_corrections.json: headlines corrected one by one. Used only while the stored headline is still exactly the
     one that was reviewed, so a re-analysed story is never overwritten with an old correction.
  2. A space is put back between a Hindi postposition and an English word stuck to it.
  3. Text that is not in Hindi at all (Bengali, for example) counts as missing, and the page then says so.
"""
import json
import re
from pathlib import Path

CORRECTIONS_FILE = Path(__file__).parent / "hindi_corrections.json"
GARBLED = re.compile(r"[\u0400-\u04FF\u0600-\u06FF\u0980-\u0DFF\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]"
                     r"|[\u0900-\u0963\u0966-\u097F][A-Za-z]|[A-Za-z][\u0900-\u0963\u0966-\u097F]")
_STUCK = re.compile(r"(?<![\u0900-\u097F])(ने|को|की|के|का|से|में|पर|और)(?=[A-Z][A-Za-z]{2,}(?![\u0900-\u097F]))")
_DEVA = re.compile(r"[\u0900-\u097F]")
_LETTER = re.compile(r"[^\W\d_]")


def corrections(path=None):
    p = Path(path or CORRECTIONS_FILE)
    return {int(k): v for k, v in json.loads(p.read_text(encoding="utf-8"))["headlines"].items()} if p.exists() else {}


def is_garbled(text):
    return bool(GARBLED.search(text or ""))


def is_hindi(text):
    """At least a fifth of the letters are Devanagari. A Hindi headline full of company names still passes."""
    letters = _LETTER.findall(text or "")
    return bool(letters) and len(_DEVA.findall(text)) >= 0.2 * len(letters)


def tidy(text):
    """Steps 2 and 3 for any Hindi field."""
    text = _STUCK.sub(r"\1 ", text or "").strip()
    return text if is_hindi(text) else ""


def headline(event_id, text, fixes):
    f = fixes.get(event_id)
    return f["to"] if f and f["from"] == text else tidy(text)
