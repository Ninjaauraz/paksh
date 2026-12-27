"""How serious a story is, for the ORDER of the front page only (homepage_rank.py). Added 27 Dec 2026, after a film controversy stood above a mine disaster.

A fixed, public rule. No AI, no opinion about an outlet, no effect on the bias bar or on what is published. It reads the publications' OWN headlines, not our text:
  grave    three or more people reported killed in one event                              x 1.6
  serious  a death or injuries, people trapped or missing, in an accident, disaster,
           attack or killing; or a mass evacuation                                          x 1.25
  light    films, television, celebrities, viral clips, unless it is about protest, detention,
           courts, elections, government or a ban; topic Entertainment (or Sports)    x 0.7 (0.6)
  plain    everything else                                                                 x 1
One publisher (owner) is one voice, and a level needs a third of the publishers, so a single loud headline decides nothing once four or more report. Grave beats serious beats light.
Headlines about old events (trials, verdicts, anniversaries, earlier years) and figures of speech ("death penalty") give no extra weight."""
import math, re
from collections import defaultdict

WEIGHT = {"grave": 1.6, "serious": 1.25, "plain": 1.0, "light": 0.7, "sport": 0.6}
SHARE, MANY, BEFORE, AFTER = 1 / 3, 3, 5, 3          # share of publishers; "several killed" starts at three; the number stands at most 5 words before the word for death ("8 workers killed") or 3 after it ("toll rises to 10")

_words = lambda s: re.compile(r"(?<![\w])(?:" + s + r")(?![\w])", re.I)
DEATH = _words(r"kill(?:s|ed|ing)?|dead|die|dies|died|deaths?|toll|bodies|fatalities|massacred?|lynched|murder(?:s|ed)?|shot dead|beheaded")
DEATH_HI = re.compile(r"मौत|मौतें|मारे गए|मारे गये|मारा गया|की हत्या|मृत(?!्यु)|जान गई|जान गंवाई|शव")
HARM = _words(r"injur(?:es|ed|ing|ies)|wound(?:s|ed)|hurt|trapped|missing|stranded|critical(?:ly)?|hospitali[sz]ed|homeless|displaced")
HARM_HI = re.compile(r"घायल|जख्मी|ज़ख्मी|फंसे|लापता|झुलस")
EVENT = _words(r"blasts?|explo(?:sion|sions|des|ded)|(?:earth)?quakes?|cyclones?|typhoons?|hurricanes?|floods?|flooding|landslides?|avalanche|stampedes?|fires?|blaze|collapses?|collapsed|crash(?:es|ed)?|accidents?|derail(?:s|ed|ment)?|"
               r"(?:air)?strikes?|airstrikes?|attack(?:s|ed)?|bomb(?:s|ing|ings|ed)?|shootings?|shelling|missiles?|drones?|capsiz(?:e|es|ed)|sinks|gas leak|outbreak|poisoning|heatwave|riots?|clash(?:es)?|encounter|gunmen|gunfire|terror(?:ist|ists)?|mine|disaster|tragedy")
EVENT_HI = re.compile(r"विस्फोट|धमाक|भूकंप|चक्रवात|बाढ़|भूस्खलन|भगदड़|आग|हादस|दुर्घटना|हमल|गोलीबारी|टक्कर|ढह|मुठभेड़|दंग|हिंसा|पलट")
MASS = _words(r"evacuat(?:es|ed|ion|ions)|mass casualty|state of emergency")
OLD = _words(r"anniversary|years? (?:on|ago|later|after)|decades? (?:on|ago|later|after)|convict(?:s|ed|ion)?|acquit(?:s|ted|tal)?|sentenced|life term|verdict|trial|death penalty|death sentence|death row|death certificates?|deadlock|"
             r"dead heat|dead end|kill(?:s|ed)? (?:the )?(?:bill|deal|proposal|mood|joy)|remember(?:s|ing|ed)?|memorial|famine|parole|bail|web series|box office|trailer|biopic")
OLD_HI = re.compile(r"बरसी|पुण्यतिथि|उम्रकैद|फांसी की सजा|दोषी करार|बरी|जमानत|साल पहले|साल बाद")
LIGHT = _words(r"films?|movies?|cinema|box office|trailers?|teasers?|actors?|actress(?:es)?|bollywood|tollywood|hollywood|starrer|co-stars?|celebrit(?:y|ies)|web series|sitcom|reality show|bigg boss|ott|screenings?|on-screen|album|singer|red carpet|viral videos?|dance videos?|horoscopes?|zodiac|memes?")
LIGHT_HI = re.compile(r"फिल्म|फ़िल्म|अभिनेता|अभिनेत्री|एक्टर|एक्ट्रेस|बॉलीवुड|बॉक्स ऑफिस|ट्रेलर|वायरल वीडियो|राशिफल|वेब सीरीज")
PUBLIC = _words(r"protest(?:s|ers|ing)?|detain(?:ed|s)?|detention|parliament|supreme court|high court|elections?|ministers?|government|govt|ban(?:s|ned)?|censor(?:s|ed|ship)?|cbfc|sedition")     # an actor detained at a protest is public affairs, not film news
PUBLIC_HI = re.compile(r"प्रदर्शन|हिरासत|संसद|सुप्रीम कोर्ट|हाई कोर्ट|हाईकोर्ट|चुनाव|मंत्री|सरकार|प्रतिबंध|सेंसर")
NUM = dict(three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12, dozen=12, dozens=24, scores=40, hundreds=100, hundred=100, thousands=1000,
           तीन=3, चार=4, पांच=5, पाँच=5, छह=6, सात=7, आठ=8, नौ=9, दस=10, दर्जन=12, दर्जनों=24, सैकड़ों=100)
_NOT_PEOPLE = re.compile(r"^(?:years?|yrs?|days?|hours?|hrs?|months?|weeks?|minutes?|km|metres?|meters?|feet|crore|lakh|per|percent|%|am|pm|साल|वर्षीय|दिन|घंटे|घंटों|करोड़|लाख|किमी|बजे)$", re.I)
_AGE = re.compile(r"at|aged?|turns", re.I)
_YEAR = re.compile(r"\b(?:19|20)\d\d\b")


def _many_killed(title):
    """A number of three or more close to a word for death: '8 killed', 'toll rises to 10', 'आठ की मौत'."""
    w = [x.strip(".,:;!?'\"‘’“”()[]|-–—") for x in title.split()]
    dead = [i for i, x in enumerate(w) if (DEATH.search(x) and not x.lower().startswith('murder')) or DEATH_HI.search(x)] + [i for i in range(len(w) - 1) if re.fullmatch(r"मारे|जान", w[i])]
    for i, x in enumerate(w):
        n = NUM.get(x.lower()) or (int(x.replace(",", "")) if re.fullmatch(r"\d{1,3}(?:,\d{2,3})*|\d{1,5}", x) else 0)
        if n < MANY or _YEAR.fullmatch(x) or (i + 1 < len(w) and _NOT_PEOPLE.match(w[i + 1])) or (i and _AGE.fullmatch(w[i - 1])): continue
        hurt = [k for k, y in enumerate(w) if HARM.search(y) or HARM_HI.search(y)]; near = min((abs(i - d) for d in dead if -AFTER <= d - i <= BEFORE and d != i), default=99)
        if near < min((abs(i - k) for k in hurt), default=99): return True          # the number belongs to the nearer word: "kills one, injures eight" is not eight killed
    return False


def level_of(title, year=None):
    """The level one headline alone speaks for."""
    t = title or ""; light = "light" if (LIGHT.search(t) or LIGHT_HI.search(t)) and not (PUBLIC.search(t) or PUBLIC_HI.search(t)) else "plain"
    if OLD.search(t) or OLD_HI.search(t) or (year and any(int(y) < year for y in _YEAR.findall(t))): return light
    if _many_killed(t): return "grave"
    death, harm, ev = DEATH.search(t) or DEATH_HI.search(t), HARM.search(t) or HARM_HI.search(t), EVENT.search(t) or EVENT_HI.search(t)
    if light == "plain" and (MASS.search(t) or (ev and (death or harm))): return "serious"
    return light


def assess(heads, topic=None, year=None):
    """heads: [(owner, headline)]. -> {level, weight, voices: {level: publishers}, publishers}"""
    best, order = {}, ("grave", "serious", "light", "plain")
    for owner, t in heads:
        x = level_of(t, year)
        if owner not in best or order.index(x) < order.index(best[owner]): best[owner] = x
    n = len(best); need = max(1, math.ceil(n * SHARE)); v = {k: sum(x == k for x in best.values()) for k in order}
    if n and v["grave"] >= need: level = "grave"
    elif n and v["grave"] + v["serious"] >= need: level = "serious"
    elif topic == "Sports": level = "sport"
    elif topic == "Entertainment" or (n and v["light"] >= need): level = "light"
    else: level = "plain"
    return dict(level=level, weight=WEIGHT[level], voices={k: x for k, x in v.items() if x}, publishers=n)


def fetch(conn, events, now):
    """{event id: assess(...)} from the headlines stored for each story."""
    try: from sources import OWNER_BY_SOURCE as OWN
    except ImportError: OWN = {}
    ids, heads = [int(e["id"]) for e in events], defaultdict(list)
    for k in range(0, len(ids), 500):
        q = ids[k:k + 500]
        for i, s, t in conn.execute(f"SELECT event_id, source, title FROM articles WHERE event_id IN ({','.join('?' * len(q))})", q): heads[i].append((OWN.get(s, s), t))
    return {int(e["id"]): assess(heads[int(e["id"])], e.get("topic"), now.year) for e in events}
