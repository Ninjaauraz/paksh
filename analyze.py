"""
analyze.py
----------
STEP 2 - the brain. Powered by Google Gemini (free tier).

Run with:   python analyze.py

PASS 1 (clustering): handled by cluster.py (embedding-based, cross-lingual),
                     with an LLM grouper kept here as a fallback.
PASS 2 (analysis):   for each event covered by 2+ outlets, produce a neutral,
                     bilingual (English + Hindi) brief, a topic, per-side framing,
                     per-outlet notes, divergence & omissions.

Hardening in this version:
  * Gemini JSON mode + tolerant parser + one retry  -> far fewer parse failures
  * bilingual brief: English neutral brief AND a faithful Hindi translation,
    so a cluster mixing English + Hindi still yields one clean brief in each
  * strict neutrality rules (attribute claims, no invented facts, no side's framing)
  * graceful degradation: if the model fails, still emit the event with correct
    coverage counts + source list (just without the written brief)

Lean is read from sources.py (YOUR config), never guessed by the AI.
The hero image is taken from the source articles (RSS), never invented.
"""

import json
import re
import os
import sys
import threading
import urllib.request
import urllib.error
from datetime import datetime, timezone

# Windows stdout defaults to cp1252 and can't encode Devanagari (Hindi) titles;
# printing one raises UnicodeEncodeError and kills the run. Force UTF-8 output.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from database import (
    init_db, get_unclustered_articles, get_articles_by_ids,
    assign_articles_to_event, insert_event,
    get_event, get_event_articles, update_event, get_recent_events_for_merge,
)
import sources
sources._load_verified_registry()   # perf phase 4A: registry is lazy now - see sources.py
from sources import LEAN_BY_SOURCE, INTERNATIONAL_SOURCES, OWNER_BY_SOURCE
try:
    from sources import VERIFIED_BY_NAME
except ImportError:                              # older sources.py / registry not generated yet
    VERIFIED_BY_NAME = {}
import cycle_timings as timings
import cluster
from source_selection import select_sources

# ---- LLM backend for the bilingual summary --------------------------------
# "ollama" = LOCAL text model (default; free, no API key, no bill)
# "gemini" = Google Gemini (needs API key + billing)
# "hybrid" = top LLM_LOCAL_BUDGET events local (free), the rest via Gemini.
# "pool"   = round-robin + fallback across the FREE provider pool (Groq, Cerebras,
#            Gemini, ...) in ai_providers.py. Fastest option; keys go in
#            ai_keys.env. Add providers/keys yourself - no code changes needed.
# Flip with PAKSH_LLM_BACKEND; pick the local model with PAKSH_LLM_MODEL.
LLM_BACKEND = os.environ.get("PAKSH_LLM_BACKEND", "ollama").lower()
OLLAMA_URL  = os.environ.get("OLLAMA_URL", "http://localhost:11434")
# Per-backend models, so hybrid can drive BOTH at once. On a CPU-only / integrated-
# GPU laptop a small local model (llama3.2:3b) keeps the local tier fast.
OLLAMA_MODEL = os.environ.get("PAKSH_LLM_LOCAL_MODEL",
                              os.environ.get("PAKSH_LLM_MODEL", "qwen3.5:4b"))
# 2026-09-25 LLM cost campaign: _ollama_generate() never sent num_ctx, so Ollama
# used ITS OWN server-side default - which this machine's real behavior shows is
# the model's full advertised context_length (131072 for llama3.2:3b, 262144 for
# qwen3.5:4b per `ollama list`/api/tags), not a small practical window. At that
# size the KV cache for even a 3-4B model demands tens of GB and the call fails
# outright with an out-of-memory error from llama-server - confirmed directly
# against this machine's real Ollama instance. Paksh's own real prompts measure
# ~3,800-4,700 tokens (build_prompt() is capped by MAX_ARTICLES_PER_EVENT/
# SUMMARY_TRUNC) - 8192 comfortably fits the largest measured prompt plus a
# ~1500-token response with real headroom, without the unbounded default.
OLLAMA_NUM_CTX = int(os.environ.get("PAKSH_LLM_OLLAMA_NUM_CTX", "8192"))
_gem_default = "gemini-2.5-flash" if LLM_BACKEND == "gemini" else "gemini-2.5-flash-lite"
GEMINI_MODEL = os.environ.get("PAKSH_LLM_GEMINI_MODEL",
                              os.environ.get("PAKSH_LLM_MODEL", _gem_default))
MODEL = GEMINI_MODEL if LLM_BACKEND == "gemini" else OLLAMA_MODEL
# hybrid only: how many top events the free local model takes before Gemini overflow.
LLM_LOCAL_BUDGET = int(os.environ.get("PAKSH_LLM_LOCAL_BUDGET", "8"))

LEAN_ORDER = ["left", "center", "right"]
# Two-tier summarization: the top LLM_EVENT_BUDGET events (ranked by rated
# breadth) get a real neutral LLM summary; everything else up to
# MAX_EVENTS_PER_RUN is published with an instant extractive summary (no model
# call). This decouples "events published" from "slow LLM calls", so a run can
# publish hundreds while only making a few dozen model calls.
LLM_EVENT_BUDGET = int(os.environ.get(
    "PAKSH_LLM_BUDGET", "30" if LLM_BACKEND == "ollama" else "300"))
# How many summaries to run AT ONCE. The summary call is the slow step and (for a
# network backend) is I/O-bound, so a small thread pool cuts wall-clock ~N-fold and
# lets the budget go up cheaply. Local Ollama on CPU is compute-bound -> default 1
# (a GPU user can raise it); Gemini -> 6. Override with PAKSH_LLM_CONCURRENCY.
LLM_CONCURRENCY = int(os.environ.get(
    "PAKSH_LLM_CONCURRENCY", "1" if LLM_BACKEND == "ollama" else "8"))
#   ^ top events that get a full LLM brief + framing. Cheap/fast on Gemini, so we
#     default much higher there; slow on local Ollama, so stay at 30. Override
#     with PAKSH_LLM_BUDGET.
MAX_EVENTS_PER_RUN = 500       # total events published per run (extractive is cheap)
MIN_SOURCES_PER_EVENT = 2
# Cross-cycle merge: fold clusters that continue a recent event INTO that event
# instead of spawning a duplicate. On by default; PAKSH_CROSS_MERGE=0 disables it.
# PAKSH_MERGE_RESUMMARISE=1 re-runs the LLM brief on a merged event (off = cheap
# arithmetic recount only, no model call).
MERGE_ENABLED = os.environ.get("PAKSH_CROSS_MERGE", "1") != "0"
MERGE_RESUMMARISE = os.environ.get("PAKSH_MERGE_RESUMMARISE", "0") == "1"
MIN_RATED_PER_EVENT = 2         # an event needs >=2 RATED outlets (real bias bar);
                                # unrated/syndication outlets add breadth, not events
# Evidence-sufficiency gate (2026-09-24 production story-quality campaign): a SEPARATE
# question from compute_content_complete() (framing completeness). MIN_USABLE_CHARS is
# a floor to reject near-empty fragments, not a "must be a long article" bar - the
# production census (event 23887/23755 investigation) found genuine, legitimate
# extractive summaries as short as 44 chars, and every one of the ~70 genuinely thin
# events had a best-available length of 0 (nothing at all, not "something short") -
# there was no observed case in the corpus where the right threshold was ambiguous.
MIN_USABLE_CHARS = 30
MAX_ARTICLES_PER_EVENT = 12     # cap tokens per event
SUMMARY_TRUNC = 300             # chars of each article summary fed to the model
# Backfill safety: when ON, a new event is dated to its NEWEST member article's publish
# date instead of "now", so a run over weeks-old backlog doesn't shove stale stories to
# the top of the created_at-DESC homepage as if they were breaking news. OFF by default
# -> the live pipeline is unchanged and genuinely fresh events still get "now". Turn ON
# only for historical backfill runs:  $env:PAKSH_BACKDATE="1"
BACKDATE = os.environ.get("PAKSH_BACKDATE", "0") == "1"

TOPICS = ["Politics", "Economy", "International", "Sports", "Crime & Law",
          "Science & Tech", "Health", "Entertainment", "Environment", "Society"]


# ------------------------------ model calls ------------------------------

def _strip_think(text: str) -> str:
    """Remove any <think>...</think> reasoning a thinking model leaks into output."""
    if not text:
        return text
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I)
    text = re.sub(r"^.*?</think>", "", text, flags=re.S | re.I)   # stray closing tag
    return text.strip()


def _ollama_generate(prompt: str, as_json: bool) -> str:
    # qwen3.x "thinks" before answering, which (under JSON mode) returns an EMPTY
    # body. Belt-and-suspenders: think:false (API switch) + /no_think (Qwen prompt
    # switch) + strip any <think> that still leaks.
    body = {"model": OLLAMA_MODEL, "prompt": prompt + "\n\n/no_think", "stream": False,
            "think": False,
            "options": {"temperature": 0.2, "num_predict": 1500, "num_ctx": OLLAMA_NUM_CTX}}
    if as_json:
        body["format"] = "json"          # force valid JSON out of the local model
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(OLLAMA_URL + "/api/generate", data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return _strip_think(json.loads(r.read().decode("utf-8")).get("response", ""))
    except urllib.error.URLError as e:
        raise RuntimeError(
            "Could not reach Ollama at " + OLLAMA_URL + ". Is it running?\n"
            "  Open the Ollama app, then run once:  ollama pull " + OLLAMA_MODEL + "\n"
            "Original error: " + str(e)) from None


def _gemini_generate(prompt: str, as_json: bool) -> str:
    from google import genai
    from google.genai import types
    import time
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY not set")
    client = genai.Client(api_key=key)
    cfg = None
    if as_json:
        # gemini-2.5-flash "thinks" by default and can spend the whole budget; disable it.
        cfg_kwargs = dict(response_mime_type="application/json",
                          temperature=0.2, max_output_tokens=8192)
        try:
            cfg = types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(thinking_budget=0), **cfg_kwargs)
        except Exception:
            cfg = types.GenerateContentConfig(**cfg_kwargs)
    # under concurrency a few calls may hit a transient 429/503 - back off and retry.
    # Phase 40D-A: DNS/socket-level failures ("getaddrinfo failed", a dropped
    # connection) added to the SAME bounded loop/backoff - Phase 40C's log audit found
    # these were the single largest reframe failure cause (1,861 occurrences) and
    # previously got ZERO retry at all, unlike 429/503/RESOURCE_EXHAUSTED/UNAVAILABLE.
    # A brief local network blip is exactly the kind of thing 2-3 short retries can
    # ride out; a genuinely down network still exhausts these 3 attempts and raises,
    # same as before - this does not turn a real outage into an infinite retry.
    for attempt in range(3):
        try:
            if cfg is None:
                return client.models.generate_content(model=GEMINI_MODEL, contents=prompt).text
            return client.models.generate_content(model=GEMINI_MODEL, contents=prompt, config=cfg).text
        except Exception as e:
            transient = any(k in str(e) for k in
                            ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE",
                             "getaddrinfo failed", "Server disconnected", "WinError"))
            if transient and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise


def _generate(prompt: str, as_json: bool, backend=None, max_billed_attempts=None) -> str:
    backend = backend or LLM_BACKEND
    if isinstance(backend, dict):
        # Phase 30C-P: `backend` is a specific provider dict (e.g. from
        # ai_providers.PROVIDERS) - the round dispatcher has already decided
        # which ONE provider to try this round. Bypasses pool_generate()'s own
        # provider-loop entirely; pool_generate() itself is untouched and still
        # backs LLM_BACKEND=="pool" exactly as before.
        from ai_providers import chat_with_provider
        return chat_with_provider(backend, prompt, as_json)
    if backend == "ollama":
        return _ollama_generate(prompt, as_json)
    if backend == "pool":
        # Round-robin + fallback across the free provider pool (Groq, Cerebras,
        # Gemini, ...). See ai_providers.py; keys live in ai_keys.env.
        # 2026-09-25: max_billed_attempts (None = unlimited, unchanged default for
        # every caller that doesn't pass it) enforces the SAME billed-attempt
        # ceiling _call_json_cached() applies to "gemini"/"ollama" - see
        # pool_generate()'s own docstring for exactly what it bounds.
        from ai_providers import pool_generate
        return pool_generate(prompt, as_json, max_billed_attempts=max_billed_attempts)
    return _gemini_generate(prompt, as_json)


def _generate_text(prompt: str, backend=None) -> str:
    return _generate(prompt, as_json=False, backend=backend)


def _call_json(prompt: str, retries: int = 1, backend=None, max_billed_attempts=None):
    """Generate JSON via the active backend, tolerant-parse it, retry once.
    If the backend itself is unreachable, raise immediately so the caller can
    fall back to an extractive summary rather than retry a dead server.
    max_billed_attempts: passed straight through to _generate() (only "pool"
    honors it - see pool_generate()'s docstring); None (default) is unchanged
    behavior for every existing caller."""
    last = None
    for _ in range(retries + 1):
        try:
            return _extract_json(_generate(prompt, as_json=True, backend=backend,
                                            max_billed_attempts=max_billed_attempts))
        except RuntimeError:
            raise
        except Exception as e:
            last = e
    raise ValueError("model/JSON failure: %s" % last)


def _repair_json(t: str) -> str:
    return re.sub(r",\s*([}\]])", r"\1", t)   # drop trailing commas


def _extract_json(text: str):
    """Tolerant parse: handle code fences, surrounding prose, trailing commas."""
    if not text:
        raise ValueError("empty response")
    t = text.strip()
    t = re.sub(r"^```(?:json)?", "", t).strip()
    t = re.sub(r"```$", "", t).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    start = min((i for i in (t.find("{"), t.find("[")) if i != -1), default=-1)
    end = max(t.rfind("}"), t.rfind("]"))
    if start != -1 and end != -1 and end > start:
        t = t[start:end + 1]
    return json.loads(_repair_json(t))


def _international_lean(name):
    """The underlying left/center/right lean of an INTERNATIONAL-tier outlet, if known -
    curated wires carry it in LEAN_BY_SOURCE, the verified foreign registry in
    VERIFIED_BY_NAME. Only consulted when a story's region has already made that
    outlet eligible to vote (see lean_of); never used to decide the region itself."""
    v = LEAN_BY_SOURCE.get(name)
    if v in LEAN_ORDER:
        return v
    v = (VERIFIED_BY_NAME.get(name) or {}).get("lean")
    return v if v in LEAN_ORDER else None


def lean_of(name, region=None):
    """`region` must already be FINAL when passed (see postprocess: region is decided
    first, from the story's own India/World classification only, never from source
    composition - that circularity was removed on purpose). Voting eligibility is
    derived FROM region, never the reverse.

    INDIA stories: unchanged rule. Foreign wires (Reuters, AP, BBC, Guardian, Al
    Jazeera, the verified foreign registry, ...) add coverage and framing, but their
    lean is set on their HOME-market spectrum, not India's, so they sit in a
    non-voting "international" tier and never move the India bias bar.

    WORLD stories: an eligible international outlet with a KNOWN lean votes on that
    lean instead - the explicit international-voting policy. An outlet whose lean we
    don't know stays "international" (non-voting) either way; this never guesses.

    Callers that don't yet know the story's final region (clustering/ranking, before
    an event has been analysed) pass no region and get the INDIA-story behaviour,
    which is the safe default - it never grants a vote a still-unclassified story
    hasn't earned."""
    if name in INTERNATIONAL_SOURCES:
        if region == "World":
            real = _international_lean(name)
            if real:
                return real
        return "international"
    # Unknown outlets (e.g. the GDELT long tail) are UNRATED: they add coverage
    # and clustering density but never vote in the Left/Centre/Right bias bar.
    return LEAN_BY_SOURCE.get(name, "unrated")


# ------------------------------ clustering (PASS 1) ------------------------------

def _cluster_articles_llm(articles):
    """Fallback grouper: ask the LLM to group. Used only if embeddings fail."""
    if len(articles) < 2:
        return []
    lines = [f'ID {a["id"]} | {a["source"]} ({a["language"]}) | {a["title"]} | {(a["summary"] or "")[:160]}'
             for a in articles]
    prompt = f"""You are grouping news articles that report THE SAME real-world event.

Articles from different Indian outlets, English and Hindi. Group ONLY those clearly
about the same specific event. A group is only worth keeping if it has articles from
2+ different outlets. Leave ungroupable articles out.

Return ONLY valid JSON: {{"clusters": [{{"article_ids": [1,2]}}]}}

Articles:
{chr(10).join(lines)}
"""
    try:
        data = _extract_json(_generate_text(prompt))
    except Exception as e:
        print(f"    clustering parse error: {e}")
        return []
    clusters, valid = [], {a["id"] for a in articles}
    for c in data.get("clusters", []):
        ids = [i for i in c.get("article_ids", []) if i in valid]
        rows = [a for a in articles if a["id"] in ids]
        if len(ids) >= 2 and len({a["source"] for a in rows}) >= MIN_SOURCES_PER_EVENT:
            clusters.append(ids)
    return clusters


def cluster_articles(articles):
    """Group same-event articles. Embedding-based first (robust + cross-lingual
    via cluster.py); falls back to the LLM grouper only if embeddings error out."""
    if len(articles) < 2:
        return []
    try:
        return cluster.cluster_articles(articles)
    except Exception as e:
        print(f"    embedding clustering unavailable ({e}); using LLM fallback")
        return _cluster_articles_llm(articles)


# ------------------------------ analysis (PASS 2) ------------------------------

_GENERIC_TITLE = re.compile(
    r"(no new coverage|provided for analysis|no coverage provided|nothing to analyse|"
    r"multiple\s+(\w+\s+){0,2}(outlets?|incidents?|events?|reports?|stories|articles?)|"
    r"diverse\s+(events?|topics?|news|stories)|various\s+(incidents?|events?|topics?)|"
    r"daily\s+(news\s+)?(roundup|digest|wrap|update))", re.I)


def _looks_generic(title) -> bool:
    """True for placeholder/refusal headlines a model emits for an empty or mixed
    cluster ('No new coverage provided for analysis', 'Multiple outlets cover diverse
    events') - we reject these so a real article headline is used instead."""
    t = (title or "").strip()
    return bool(t) and bool(_GENERIC_TITLE.search(t))


def build_prompt(articles, region=None, pdi_context=None) -> str:
    """pdi_context: OPTIONAL pre-formatted text from pdi.format_payload_for_analyze()
    (final PDI campaign) - never raw external content, never a required argument.
    None (the default, and what every existing caller still passes) reproduces this
    function's prior output byte-for-byte; PDI's own information-value gate and
    every existing test predate this parameter and remain valid unmodified. When
    given, it is appended as clearly-labeled SUPPLEMENTARY discourse context, never
    inside the COVERAGE block that establishes facts, and the instructions below
    tell the model explicitly that it is not verified evidence, may not become a
    fact or a claimed consensus, and should only sharpen the SAME summary/framing
    fields already defined - no new output field, no visible "Reddit says" section,
    no change to the JSON schema this function asks for."""
    _LEANWORD = {"left": "left-leaning", "center": "centrist",
                 "right": "right-leaning", "unrated": "unrated",
                 "international": "international wire"}
    # Balance the budget across leans: guarantee up to MIN_PER_LEAN articles from EACH
    # covered lean before filling the rest, so a side whose articles sort past the cap
    # is never dropped from the prompt (which would leave the model with no framing for a
    # side the coverage list still shows). WHICH articles fill those slots is decided by
    # source_selection.select_sources: independent reports first (a wire story republished
    # under several mastheads is one report), then factual richness, regional spread,
    # freshness and registry credibility - see docs/SOURCE_SELECTION_ALGORITHM.md.
    # It chooses only among this event's own articles; the bias bar is unaffected.
    MIN_PER_LEAN = 2
    picked = select_sources(articles, lean_of=lean_of,
                            owner_of=lambda n: OWNER_BY_SOURCE.get(n, n),
                            k=MAX_ARTICLES_PER_EVENT, min_per_lean=MIN_PER_LEAN)
    # Phase 22C: optional direct-URL metadata enrichment for thin/empty article
    # summaries (source_enrichment.py). Additive only - articles.summary itself is
    # never touched; this returns a derived, in-memory string only, and only for
    # the `picked` subset that actually reaches this prompt (not the full cluster,
    # which can be far larger and would otherwise fetch articles the model never
    # sees). Non-fatal by the same convention export_static.py already uses for
    # storylines: an import or runtime failure here must never break analysis -
    # the prompt falls back to each article's own unmodified summary exactly as
    # before Phase 22C existed.
    try:
        from source_enrichment import get_combined_summary_for_article as _enrich_summary
    except Exception:
        _enrich_summary = None

    def _summary_for_prompt(a):
        if _enrich_summary is None:
            return a["summary"] or "(none)"
        try:
            return _enrich_summary(a) or "(none)"
        except Exception:
            return a["summary"] or "(none)"

    # The lean shown here must be the one postprocess() will COUNT. `region` is known only on the
    # retry (it is the first attempt's own output); for a World story an international outlet with a
    # known underlying lean votes on it (see lean_of), and the owner-count line below already says so.
    # Labelling those outlets "international wire" regardless left the model with a covered side and
    # no outlet it could attribute to that side, so it wrote no framing for it and the story was hidden
    # by the completeness gate: 40% of World-story sides held only by such outlets ended up with no
    # framing (docs/SOURCE_DIVERSITY_PHASE2.md). region=None (first attempt) and India are unchanged.
    blocks = [
        f'OUTLET: {a["source"]}  [lean: {_LEANWORD[lean_of(a["source"], region)]}, language: {a["language"]}]\n'
        f'HEADLINE: {a["title"]}\nSUMMARY: {_summary_for_prompt(a)[:SUMMARY_TRUNC]}'
        for a in picked
    ]
    # Per-side DISTINCT-OWNER counts - the SAME one-vote-per-owner arithmetic postprocess()
    # uses for the real bias bar - given as explicit context so the model can write "the sole
    # rated outlet..." instead of "X-leaning outlets..." for a one-owner side without having to
    # infer the count itself from the OUTLET blocks below. (This is a wording hint only; the
    # authoritative count that gates what actually gets stored is computed later, in
    # postprocess, from the story's finalized region.)
    #
    # `region` is None on the first call (the story's region isn't known yet - it's the
    # model's OWN output, so passing it here would be circular; see lean_of()'s docstring).
    # On analyze_event()'s bounded retry, the first attempt's resolved region IS known and
    # is passed in, so a World story's international-tier outlet with a KNOWN underlying
    # lean (see lean_of) is correctly counted as a voting owner here too - matching what
    # postprocess() will authoritatively compute, instead of always showing the model
    # "0 owners" for a side that postprocess() will end up voting in.
    owner_counts = {
        side: len({OWNER_BY_SOURCE.get(a["source"], a["source"])
                   for a in articles if lean_of(a["source"], region) == side})
        for side in LEAN_ORDER
    }
    counts_line = "LEFT: %d owner(s) - CENTRE: %d owner(s) - RIGHT: %d owner(s)" % (
        owner_counts["left"], owner_counts["center"], owner_counts["right"])

    # Optional PDI enrichment (final campaign) - absent for the overwhelming majority
    # of stories (pdi_context is None whenever PDI hasn't run, found nothing, or
    # this caller simply doesn't pass one - every existing caller in the repo). When
    # present, it is supplementary discourse context, explicitly never evidence -
    # see this function's own docstring and pdi.format_payload_for_analyze().
    pdi_block = ""
    if pdi_context:
        pdi_block = f"""
PUBLIC DISCOURSE CONTEXT (supplementary - NOT verified Paksh evidence):
The material below is a compact summary of independent public/specialist commentary
found separately from the COVERAGE above. Treat every line as a question,
interpretation, uncertainty, or disagreement raised by outside commentators - NEVER
as an established fact, and never as evidence of "public opinion" or consensus. If
the COVERAGE above already answers a question or resolves an uncertainty listed
here, use the COVERAGE's own answer and ignore this material's framing of it as
unresolved. If it does not, you may note the open question/interpretation ONLY if
clearly attributed as commentary (e.g. "some commentary has also raised questions
about whether...") - never write "people think", "public opinion is", or anything
implying consensus. Do not create a separate section, heading, or bullet list for
this material in your JSON output; use it only, where genuinely warranted, to
sharpen the SAME summary/framing fields already defined above. If this material
does not add anything a careful reader would want to know, ignore it entirely and
do not mention it.

{pdi_context}
"""

    return f"""You are a neutral news engine for "Paksh", a media-transparency
tool for India. Below is coverage of ONE event from several Indian outlets
(English and Hindi), each tagged with its editorially-assigned political lean.
Produce (1) a neutral account that lets a reader who knows nothing about the event
understand what happened, as far as the supplied coverage supports it, and (2) a
CONCRETE, attributed description of how each side is framing the story.

WRITE WITH SUBSTANCE, NOT HEDGING - AND ONLY AS MUCH AS THE EVIDENCE SUPPORTS:
- Read every OUTLET block below before writing anything. Synthesize ACROSS all of them:
  combine complementary details, include a concrete fact even if only one credible
  outlet reports it, and merge duplicate wording without losing information. Do not
  simply rewrite one article and ignore the rest.
- State plainly what actually happened. Lead with the concrete facts: who did what,
  when, where, and the specific numbers, names, dates, amounts, locations, counts and
  stated actions in the coverage. Keep every such concrete detail that appears in a
  headline or excerpt; never drop a name, figure or date that is there.
- Identify what KIND of story this is and extract the details that actually matter for
  it - for example: a crime story calls for the victim/accused/suspect, what allegedly
  happened, and any arrest/charge/investigation status; a policy or political story
  calls for who announced what, which body is involved, who is affected, and what
  opposing/supporting voices said; a court case calls for the court, the parties, what
  was decided or challenged, and what happens next; a disaster/accident calls for
  location, casualties, scale, cause, and response; sport calls for the competition,
  result, venue and decisive stats; business/economy calls for the company, the
  deal/amount, the parties, and the stated reason. These are examples of the KIND of
  detail worth looking for, not a checklist to force - include only what THIS coverage
  actually supports, and skip whatever doesn't apply to this story.
- USE THE COVERAGE'S OWN WORDS FOR NAMES AND DETAILS. Write names, titles, company
  names, places and figures exactly as the coverage gives them. Do not add first
  names, full company names, ages, affiliations or any other detail from your own
  knowledge, even when you are confident it is correct.
- DEPTH FOLLOWS THE EVIDENCE. There is no target length and no fixed number of
  sentences. Headlines alone support a short account, and you stop there. When the
  excerpts carry real detail - a sequence of events, dates, figures, quotes, reactions,
  or background that the coverage itself reports, or several outlets each adding
  distinct facts - use it, so that a reader comes away understanding the event, how it
  came about and what followed, as far as the coverage says, without opening the
  articles. Do not squeeze a well-documented story into a bare gist, and do not pad a
  thin one. Never repeat a fact; every sentence must add something the previous one
  did not.
- THIN MATERIAL: many SUMMARY lines are only the headline repeated, or a short
  excerpt of an article you have NOT seen in full. When the material is mostly
  headlines or very short excerpts, state only what is directly stated there and stop.
- NEVER DESCRIBE WHAT THE COVERAGE LACKS. You are given headlines and short excerpts,
  not the full reports, so a detail missing from what you were given says nothing about
  whether the reporting contains it. Never write "details were not provided", "the
  coverage did not specify", "it is unclear from the reports", "further information was
  not available" or anything like it. Call something unknown, undisclosed or unresolved
  only when a source in the coverage itself says so (e.g. "police declined to name the
  suspect"), and attribute it.
- CONTEXT AND SEQUENCE: include background, earlier developments or chronology when
  the supplied material itself states them, and order events as they happened when the
  coverage gives times or dates. Do not add background from your own knowledge.
- SIGNIFICANCE: say why the story matters only when the reporting itself says so, and
  attribute it ("officials said the change affects 3 million workers"). Never add your
  own implications.
- NO INTERPRETIVE FILLER: do not insert or close with commentary such as "highlights",
  "underscores", "signals", "aims to", "raises questions", "could have significant
  implications", unless a source states that and you attribute it. End on the last
  concrete fact, not on a summarising or scene-setting sentence.
- Strip filler, PR language and empty hedging ("sources say", "it is believed",
  "in a significant development"). Strip jargon; use plain words.
- WRITE PAKSH'S OWN FACTUAL SYNTHESIS, not a narration of who reported what. The OUTLET
  blocks below are evidence for establishing the facts, not something to describe in the
  summary itself. State the facts directly - "The Election Commission faced renewed calls
  to resign after..." - never "The Hindu reported that...", "According to India Today...",
  "NDTV said that...", "As reported by Reuters...", or any other phrasing that narrates
  which outlet supplied a fact. This is a different thing from attributing a claim,
  allegation or statement to the ACTOR who actually made it - keep that exactly as the
  coverage states it ("the opposition alleged...", "the government denied...", "X accused Y
  of..."), since the identity of who said or did something is itself part of the fact. The
  rule is specifically: never name a NEWS OUTLET as the source of a fact in the summary.

ATTRIBUTION - keep these registers distinct, never blur one into another:
  FACT: something the coverage reports as established ("The man was arrested on Tuesday.")
  ALLEGATION: something authorities/a party claims but that isn't established fact
    ("Police alleged he was involved.")
  CLAIM: a stated position, not independently verified ("The minister said the policy
    would reduce costs.")
  DISPUTED CLAIM: the coverage itself disagrees ("The government said X, while the
    opposition disputed the claim" / "One report said X while another said Y.") Never
    silently pick a side when outlets conflict.
  IDENTITY LABEL: an occupation, role, or title a source attaches to a NAMED PERSON is
    not automatically a stated fact. If sources materially disagree on how they identify
    someone (e.g. one calls her a "model", another a "student"), or only a minority of
    the coverage uses a specific label, do NOT adopt it as the neutral description.
    Either omit the label entirely (name the person and describe what they did, with no
    occupation/role tag) or attribute it explicitly ("one report described her as...").
    Do NOT invent a "separate incident" explanation to avoid an unresolved identity
    conflict - if the coverage describes what is clearly the same person and the same
    specific action, treat it as one person, one incident, with an unresolved or
    attributed label, never two different events.
Use whichever the coverage actually supports: accused, alleged, suspected, police said,
prosecutors said, investigators said, according to court documents, the government said.
Never convert an allegation into a stated fact. Never infer guilt, motive, cause, or a
future consequence the coverage itself does not state.

STRICT NEUTRALITY - never cross these:
- Use ONLY facts and claims present in the coverage below. Never invent facts,
  quotes, numbers, names, causes or consequences.
- The same rule applies to WHO or WHAT a name refers to. When an acronym, organization,
  person, or place could plausibly refer to more than one real-world identity, use the
  identity the coverage below itself establishes - never substitute a different, more
  familiar identity from your own general knowledge just because it shares the same name
  or acronym. If the coverage doesn't establish which one is meant, keep the reference as
  given rather than guessing.
- Do not add historical, background, or superlative claims not explicitly supported by
  the coverage (e.g. "first", "unprecedented", "historic", "largest", "record", or
  similar comparisons). If the coverage itself makes such a claim, report it attributed,
  like any other claim. This does not limit ordinary synthesis - combining facts,
  chronology, paraphrase, and comparing emphasis across sources remain expected.
- Describe ONLY what the coverage says. Do NOT add downstream consequences ("this
  could lead to X"), motives the outlets did not state, or any praise or blame the
  outlets did not themselves make.
- Give NO verdict on who is right and do NOT fact-check. Purely descriptive.
- Attribute every contested claim to who makes it ("the government said", "the
  opposition alleged", "police claimed") rather than stating it as fact.
- If outlets conflict, state the disagreement neutrally; do not pick a winner. Describe the
  conflict by WHAT is claimed and by whom in the story ("the government said X, while the
  opposition said Y", "one report said X while another said Y"), never by naming the
  publications that reported each version.
- The neutral title and summary must not adopt any outlet's loaded words or framing,
  and must NOT name individual publications - describe the event, not who reported it.

FRAMING - a per-side BULLET SUMMARY (like Ground News), COMPARATIVE, concrete and specific:
- First identify what is COMMON across ALL sides' coverage (the facts nobody disputes) -
  do not restate these in the bullets. Then, for EACH lean, write bullets on what THAT
  side emphasizes MORE than the others: which facts/claims/quotes/numbers/causes/
  consequences it leads with, stresses or omits relative to the other sides' coverage.
  A bullet describes comparative emphasis, not a fresh independent summary of that side
  read in isolation - the reader should see the difference at a glance across the columns.
- 1-5 SHORT bullets per side, however many the evidence genuinely supports. One meaningful
  difference is one sentence; do not pad to a fixed count. Each bullet is ONE crisp point
  WITH the detail cited.
- Model the substance (not the length) on:
    "Framed the funding row as a national-security concern, stressing the foreign-donation angle, while other coverage led with the audit demand."
    "The sole rated outlet in this tier led with the opposition's court-monitored-audit demand."
  NOT vague ("emphasised different aspects", "focused on the situation").
- COVERAGE COUNTS below gives each side's distinct rated-owner count. A side with 2+ owners
  is referred to COLLECTIVELY ("...outlets"); a side with EXACTLY 1 owner must be written as
  "the sole rated outlet reporting this..." (or equivalent natural phrasing) - NEVER as if
  one publisher speaks for its whole side. Never name, quote or single out any publication.
- Describe what the reporting foregrounds - "emphasises", "highlights", "gives more
  attention to", "frames around", "mentions X while giving less attention to Y". NEVER
  claim motive or intent ("wants readers to believe", "is hiding", "is trying to"). You are
  analysing the reporting, not the newsroom's intentions.
- Draw ONLY on the OUTLET blocks below; never invent a position, number, quote, cause or
  consequence. Attribute contested claims to who makes them.
- Outlets tagged [lean: unrated] or [lean: international wire] are EVIDENCE ONLY: real
  facts, quotes and context you may use in the neutral summary, or to add color to a rated
  side's framing - but they never define a rated side's position by themselves, never get
  their own framing bullet, and an unrated outlet's angle is never attributed to a lean.
- If a side's coverage just tracks the neutral facts with no distinct frame, say so in a
  SINGLE bullet (e.g. "Largely reported the events without a distinct frame"). Do NOT
  manufacture a difference that is not in the text.
- If a lean has no outlet in the coverage, set its framing to an empty array [].

BILINGUAL OUTPUT IS MANDATORY. Write ENGLISH first, then a faithful, natural HINDI
(Devanagari) translation of EVERY field. The Hindi fields (title_hi, summary_hi,
and each side of framing_hi) are REQUIRED and must NEVER be empty,
omitted or left in English - always provide the Hindi translation. A response missing
any Hindi field, or with an English value in a _hi field, is INVALID.

Return ONLY a JSON object with these keys:
{{
  "title": "neutral English headline IN ENGLISH ONLY (never Hindi/Devanagari), max ~12 words, no loaded words, no publication named",
  "summary": "a direct, information-dense neutral account IN ENGLISH ONLY, written as ONE coherent paragraph (never multiple paragraphs, bullet points, numbered points, or an outlet-by-outlet 'X reported this, Y reported that' structure). Its length follows the evidence: short when the coverage is only headlines, a fuller multi-part account when the coverage supplies real detail - but still one paragraph, not a longer one broken up. Include what happened, who/what is directly involved, when and where, the concrete facts, names and figures, what authorities/officials said or did, any disputed claims properly attributed, chronology or context ONLY where the coverage itself states it, and current status ONLY if the coverage states it. No filler, no hedging, no padding, no interpretive commentary, no statement about what the coverage does not say, no publication named as the source of a fact",
  "title_hi": "REQUIRED - Hindi (Devanagari) translation of the title, never empty, Hindi script only",
  "summary_hi": "REQUIRED - Hindi (Devanagari) translation of the summary, never empty, Hindi script only, same ONE-paragraph form as summary (no separate paragraph breaks, lists or outlet-by-outlet structure introduced in translation)",
  "framing": {{
    "left": ["IN ENGLISH ONLY (never Hindi/Devanagari) - 1-5 short bullets on what left-side coverage comparatively emphasizes vs the other sides; each a concrete claim/number/emphasis, no outlet named; [] if no left outlet"],
    "center": ["IN ENGLISH ONLY - 1-5 short bullets, same comparative rule for centrist coverage; [] if none"],
    "right": ["IN ENGLISH ONLY - 1-5 short bullets, same comparative rule for right-side coverage; [] if none"]
  }},
  "framing_hi": {{ "left": ["IN HINDI/DEVANAGARI ONLY (never English) - same points as framing.left, same order"], "center": ["Hindi/Devanagari only, same as framing.center"], "right": ["Hindi/Devanagari only, same as framing.right"] }},
  "topic": "exactly one of {TOPICS}. Choose by the story's PRIMARY SUBSTANTIVE SUBJECT - PROCESS IS NOT SUBJECT: a court case, FIR, police action, SIT/CBI/ED investigation, audit, notice, hearing, complaint or legal challenge makes a story Crime & Law ONLY when the crime or legal matter IS what the story is substantively about; when that institution/process is merely how an infrastructure, administration, economy, politics, environment or technology story is being reported (e.g. a court permitting a port project, a government refunding exam fees, a religious body warning a politician), classify by that underlying subject instead, not by the institution handling it. International = events occurring mainly outside India (foreign politics, wars, foreign disasters). Environment = climate, weather, pollution, natural disasters inside India. Crime & Law = courts, police, crime as the story's own subject, not merely its reporting mechanism. Choose the single best fit by the story's MAIN subject, not an incidental mention.",
  "region": "India or World - 'India' ONLY if India, or an Indian party's own action, is SUBSTANTIVELY central to the story - not merely because an Indian person, company or place is mentioned in passing. A story mainly about other countries (e.g. Nepal, China, Afghanistan, Bangladesh, or a foreign company/individual) stays 'World' even if an Indian name or detail appears briefly within it. 'India' remains correct when India is a genuine party to the matter even though a foreign country is also involved (India-US trade talks, India-China border developments, an Indian company's own overseas operations when India's stake is the story)."
}}

COVERAGE COUNTS (distinct rated owners per side - see the sole-outlet wording rule above):
{counts_line}

COVERAGE:
{(chr(10) + "---" + chr(10)).join(blocks)}
{pdi_block}"""


# A side needs at least this many DISTINCT OWNERS (the same "unique coverage" the bias bar
# counts) before we synthesise its bullet summary. A side with ZERO owners still gets no
# summary (there is nothing to summarise) - the UI shows "Not enough unique coverage" only
# below that floor. At exactly one owner, a summary IS produced, but build_prompt() tells the
# model to write it as "the sole rated outlet reporting..." rather than "X-leaning outlets...",
# so one publisher is never presented as its wing's consensus. Editorial knob: raise to demand
# more owners before summarising a side at all.
MIN_SIDE_OWNERS = 1

def _clean_framing(raw_framing, coverage):
    """Normalise per-side framing to a LIST of clean bullet points, and keep a side ONLY
    when it has enough unique coverage (>= MIN_SIDE_OWNERS distinct owners). This stops the
    model fabricating a side's framing out of nothing and stops one outlet speaking for a
    whole wing. Accepts either a list of bullets (preferred) or a legacy string (wrapped)."""
    fr = raw_framing if isinstance(raw_framing, dict) else {}
    out = {}
    for side in LEAN_ORDER:
        if coverage.get(side, {}).get("count", 0) < MIN_SIDE_OWNERS:
            continue
        val = fr.get(side)
        if isinstance(val, list):
            bullets = [b.strip() for b in val if isinstance(b, str) and b.strip()]
        elif isinstance(val, str):
            bullets = [val.strip()] if val.strip() else []
        else:
            bullets = []
        bullets = [b[:400] for b in bullets][:6]   # cap bullet length + count
        if bullets:
            out[side] = bullets
    return out


def has_framing(value) -> bool:
    """True if a per-side framing value carries real text. Tolerates BOTH the current
    list-of-bullets shape and the legacy single-string shape, so every consumer
    (reframe/audit/stats) can test emptiness without crashing on the other shape."""
    if isinstance(value, list):
        return any(isinstance(x, str) and x.strip() for x in value)
    return bool(isinstance(value, str) and value.strip())


# Paksh 7B: the publication-completeness predicate. Reuses has_framing()/MIN_SIDE_OWNERS
# unchanged - this promotes reframe.py's existing "which sides are missing" selection
# logic to a publication gate, rather than inventing a second, subtly different rule.
# Extractive events (Option A, approved) are ALWAYS complete: they never claim to have
# framing (the frontend already discloses them as "Auto-summary"), so the gate protects
# the LLM tier specifically, where framing is contractually expected but can silently
# come back empty for a side that has real coverage.
def compute_content_complete(coverage: dict, framing: dict, summary_method: str) -> bool:
    if summary_method != "llm":
        return True
    for side in LEAN_ORDER:
        if (coverage.get(side) or {}).get("count", 0) >= MIN_SIDE_OWNERS and not has_framing(framing.get(side)):
            return False
    return True


EVIDENCE_PUBLISHABLE = "PUBLISHABLE"
EVIDENCE_NEEDS_REVIEW = "NEEDS_REVIEW"
EVIDENCE_INSUFFICIENT = "INSUFFICIENT_EVIDENCE"


# 2026-09-24 production story-quality campaign (event #23887/#23755): a SEPARATE,
# additive gate from compute_content_complete() above. That gate deliberately treats
# every non-"llm" summary as complete (an approved decision - see its own docstring),
# because it only ever asked "is FRAMING done", and an extractive event never claims
# framing at all. It was never asked, and never answered, "does the SUMMARY itself
# contain any substantive evidence" - that question is what let a bare title-echo
# ("<title> apnews.com") through as a fully "complete" story despite a real 131-char
# analytical sentence sitting unused in the very same cluster (event #23887), and the
# same defect at 42-article scale (event #23755). This function answers ONLY that
# question; it must never replace, duplicate, or weaken compute_content_complete(),
# never touch framing, and never consider PDI (PDI enriches an already-publishable
# story - it cannot manufacture the canonical evidence needed to clear this gate).
def compute_evidence_status(summary: str, title: str, summary_method: str, articles: list) -> tuple:
    """-> (status, reason). status is one of EVIDENCE_PUBLISHABLE/EVIDENCE_NEEDS_REVIEW/
    EVIDENCE_INSUFFICIENT. Pure function - no network, no DB, no LLM - so it can be
    unit-tested from a fixture and re-run identically as a read-only corpus audit.

    - A "llm" summary is PUBLISHABLE if - and only if - it actually contains real
      synthesized prose: non-empty, at least MIN_USABLE_CHARS long, and not a bare
      echo of the title. Verified against the production corpus (20-event contrast
      sample): every sampled GEMINI output was genuine, non-echoed prose, even when
      its INPUT material was thin - synthesis is not extraction, and this function
      must not punish the LLM tier for a failure mode (bare title echo) that is
      specific to the extractive path. 2026-09-25 LLM cost campaign: a real
      benchmark of a SMALLER local model (llama3.2:3b) found the opposite failure
      mode the 20-event Gemini sample never produced - a syntactically valid
      response with `summary_method=="llm"` but a genuinely EMPTY summary field, in
      8/16 benchmark events. The tag "llm" alone was never meant to be a substitute
      for actually checking the content - it was a reasonable shortcut ONLY because
      every sample checked at the time happened to contain real prose. This
      length+echo check restores exactly that original guarantee instead of
      widening it to models that don't uphold it. A short-but-real llm summary
      (below MIN_USABLE_CHARS but genuine, non-echo prose) is NOT rejected here -
      it falls through to the same "short is not incomplete" rule below that
      already protects legitimate short extractive stories.
    - A non-"llm" (or now-disqualified "llm") summary that is itself real prose -
      not a title echo - is PUBLISHABLE. Most extractive events are exactly this (a
      genuinely short but real sentence); short is not the same as incomplete.
    - Otherwise: if a BETTER summary exists among the member articles (>=
      MIN_USABLE_CHARS of real, non-echo text) that was not used, this is a
      repairable PICKER failure, not a missing-evidence problem - NEEDS_REVIEW.
      _representative() (above) has since been fixed to prefer usable text over raw
      length, so this should be rare for anything analysed going forward; it exists
      for events that were analysed under the old picker.
    - Otherwise nothing substantive exists anywhere in the cluster yet -
      INSUFFICIENT_EVIDENCE. The event is NOT deleted and NOT modified by this
      function - it stays in the database exactly as analysed, and becomes eligible
      again automatically the next time it is re-processed with more or better
      articles (e.g. a merge adds a new outlet with real text)."""
    if (summary_method == "llm" and summary and len(summary.strip()) >= MIN_USABLE_CHARS
            and not is_title_echo(summary, title)):
        return EVIDENCE_PUBLISHABLE, "llm_synthesized"
    if summary and not is_title_echo(summary, title):
        return EVIDENCE_PUBLISHABLE, "extractive_real_text"
    best = max((len(_usable_article_text(a)) for a in articles), default=0)
    if best >= MIN_USABLE_CHARS:
        return EVIDENCE_NEEDS_REVIEW, "better_evidence_available_unused"
    return EVIDENCE_INSUFFICIENT, "no_substantive_evidence"


# Paksh separates three layers, and a summary that blurs them back together is a real
# regression even though nothing in it is factually wrong:
#   EVIDENCE  - which sources support the story and what each one says (sources_out below).
#   SUMMARY   - Paksh's own concise, factual synthesis of what happened.
#   COVERAGE  - how different outlets covered it (coverage_out below, the bias bar).
# A summary that narrates "The Hindu reported that... NDTV said that..." collapses SUMMARY
# back into EVIDENCE/COVERAGE - the reader gets a chain of mini-attributions instead of the
# facts. build_prompt() above instructs the model not to do this (WRITE WITH SUBSTANCE
# block); detect_media_attribution() is the matching diagnostic, used only by tests/audits
# to catch a regression - it never rejects, rewrites or gates a real event.
_ATTRIBUTION_VERBS = r"(?:reported|reports|reporting|said|stated|found|revealed|noted|wrote|claimed)"


def detect_media_attribution(text):
    """DIAGNOSTIC ONLY (Fix 4, post-launch audit) - flags likely media-OUTLET-attribution
    phrasing in a generated summary: "The Hindu reported that...", "NDTV said that...",
    "According to Reuters...". Returns the list of matched substrings (empty = clean); never
    modifies `text`, never used to auto-reject or auto-rewrite a summary - a signal for
    tests/audits to review, nothing more.

    Deliberately reuses the SAME outlet vocabulary the rest of the pipeline already
    maintains for editorial reasons (sources.LEAN_BY_SOURCE / OWNER_BY_SOURCE), rather than
    a second, separately-maintained blacklist of outlet names - this is precisely why a
    legitimate ACTOR attribution ("the Election Commission said", "the opposition alleged",
    "the government denied") is never flagged: those actors are not in the outlet roster, so
    they never match. The two roster-agnostic phrasings below ("according to X", "as
    reported by X") are scoped to a following proper-noun-like span so they catch a named
    outlet not yet in the roster (a wire agency, a newly-added GDELT source) without also
    catching "according to the government" or similar lowercase-led actor references."""
    if not text:
        return []
    hits = []
    outlet_names = {n for n in (set(LEAN_BY_SOURCE) | set(OWNER_BY_SOURCE.values())) if n}
    for name in sorted(outlet_names, key=len, reverse=True):
        hits += [m.group(0) for m in re.finditer(rf"\b{re.escape(name)}\s+{_ATTRIBUTION_VERBS}\b", text)]
    for pat in (r"\b(?i:according to)\s+[A-Z][\w&.'-]*(?:\s+[A-Z][\w&.'-]*){0,3}",
                r"\b(?i:as reported by)\s+[A-Z][\w&.'-]*(?:\s+[A-Z][\w&.'-]*){0,3}"):
        hits += [m.group(0) for m in re.finditer(pat, text)]
    return hits


def postprocess(raw, articles) -> dict:
    """Turn the model's (parsed) output + the articles into the stored event.
    Pure function - no network - so it is unit-testable. The neutral brief comes
    from the model; the bias breakdown is pure arithmetic on OUR fixed lean
    labels (no AI decides bias)."""
    raw = raw or {}

    # Region is decided FIRST, from the story's own classification (the model's own
    # "region" field, or a text-only guess) and ONLY from that - never from source/
    # coverage composition. Voting eligibility (below) is derived FROM this finalized
    # region; it must never feed back into it, or region and eligibility would each
    # depend on the other (approved fix - see CLAUDE.md/the international-voting audit).
    blob = " ".join([raw.get("title", ""), raw.get("summary", "")]
                    + [a.get("title", "") for a in articles])
    region = raw.get("region")
    if region not in ("India", "World"):
        region = _guess_region(blob)

    for a in articles:
        a["lean"] = lean_of(a["source"], region)
    hero = next((a.get("image_url") for a in articles if a.get("image_url")), "")

    # source list: outlet, its OWNER, fixed lean, language, link, and its headline.
    # `owner` lets the UI group co-owned mastheads (Times of India + Navbharat Times)
    # and show WHY they count as one vote.
    sources_out = []
    for a in articles:
        sources_out.append({
            "source": a["source"], "owner": OWNER_BY_SOURCE.get(a["source"], a["source"]),
            "lean": a["lean"], "language": a["language"],
            "url": a["url"], "headline": a["title"],
        })

    # coverage = ONE VOTE PER OWNER on each side. Co-owned mastheads (e.g. The Times
    # of India + Navbharat Times, both Times Group) count ONCE, never per masthead
    # and never per article. `count` is the vote (distinct OWNERS); `sources` keeps
    # every distinct masthead for display, and `owners` is the distinct owner list.
    # AI decides nothing here - this is pure arithmetic on OUR fixed lean + owner labels.
    coverage_out = {}
    for side in LEAN_ORDER:
        names = sorted({s["source"] for s in sources_out if s["lean"] == side})
        owners = sorted({OWNER_BY_SOURCE.get(n, n) for n in names})
        coverage_out[side] = {"count": len(owners), "sources": names, "owners": owners}
    # foreign wires: counted for breadth + shown as international coverage, never voting
    intl_names = sorted({s["source"] for s in sources_out if s["lean"] == "international"})
    coverage_out["international"] = {"count": len(intl_names), "sources": intl_names}
    # unrated outlets (GDELT long tail): counted for breadth, never for lean
    unrated_names = sorted({s["source"] for s in sources_out if s["lean"] == "unrated"})
    coverage_out["unrated"] = {"count": len(unrated_names), "sources": unrated_names}

    topic = raw.get("topic", "Society")
    if topic not in TOPICS:
        topic = "Society"

    points = raw.get("summary_points") or []
    degraded = not (raw.get("title") or raw.get("summary") or points)
    title = raw.get("title") or (articles[0]["title"] if articles else "Untitled event")
    summary_method = raw.get("summary_method", "llm")
    framing_clean = _clean_framing(raw.get("framing"), coverage_out)
    evidence_status, evidence_reason = compute_evidence_status(
        raw.get("summary", ""), title, summary_method, articles)

    return {
        "title": title,
        "summary": raw.get("summary", ""),
        "summary_points": points,
        "title_hi": raw.get("title_hi", ""),
        "summary_hi": raw.get("summary_hi", ""),
        "summary_points_hi": raw.get("summary_points_hi", []) or [],
        "framing": framing_clean,
        "framing_hi": _clean_framing(raw.get("framing_hi"), coverage_out),
        "topic": topic,
        "region": region,
        # Real-world publish time = the NEWEST member-article's publish date (RSS gives a
        # true timestamp; GDELT only a date). This is what the feed shows as "x ago" so the
        # label reflects when the NEWS happened, not when our pipeline last touched it. None
        # when nothing parses; every consumer falls back to created_at. Never affects bias.
        "published_at": _event_created_at(articles),
        "image_url": hero,
        "sources": sources_out,
        "coverage": coverage_out,
        "total_sources": len({s["source"] for s in sources_out}),
        "degraded": degraded,
        "summary_method": summary_method,
        # Paksh 7B: persisted publication-completeness gate (see compute_content_complete).
        # Absence of this key (any event written before this field existed) is the
        # grandfather signal every reader (database.py/supabase_content.py/the Supabase
        # search RPC) treats as publishable - only an explicit False hides an event.
        "content_complete": compute_content_complete(coverage_out, framing_clean, summary_method),
        # 2026-09-24 story-quality campaign: persisted evidence-sufficiency gate (see
        # compute_evidence_status). SEPARATE from content_complete above - this is about
        # whether the SUMMARY has substantive evidence at all, not whether framing is
        # done. Absence of this key (any event written before this field existed) is
        # the same grandfather signal content_complete already uses - only an explicit
        # NEEDS_REVIEW/INSUFFICIENT_EVIDENCE hides an event (see database._is_publishable).
        "evidence_status": evidence_status,
        "evidence_reason": evidence_reason,
    }


def _first_sentences(text, n=2):
    """First n sentences of a blurb (handles the Hindi danda ।)."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    if not t:
        return ""
    parts = re.split(r"(?<=[.!?।])\s+", t)
    return " ".join(parts[:n]).strip()


_TOPIC_HINTS = [
    ("Sports", ["cricket", "fifa", "world cup", "odi", "test match", "t20", "ipl",
                "football", "wicket", "batsman", "bowler", "tournament", "league",
                "olympic", "badminton", "tennis", "athletics", "medal", "tri-series",
                "innings", "fifty", "century", "ball", "क्रिकेट", "मैच", "वर्ल्ड कप",
                "फुटबॉल", "विकेट", "ओलंपिक", "फिफा", "रन", "शतक"]),
    ("Entertainment", ["film ", "movie", "actor", "actress", "bollywood", "box office",
                       " review", "trailer", "cinema", "फिल्म", "अभिनेता", "बॉलीवुड",
                       "मूवी", "रिव्यू"]),
    ("Economy", ["stock", "market", "sensex", "nifty", " ipo", "rupee", " gdp",
                 "inflation", " rbi", " sebi", "crore", "tariff", "trade deal",
                 "oil price", " gold", "silver", "investor", "economy", "शेयर",
                 "बाजार", "रुपया", "महंगाई", "सोना", "चांदी", "निवेश", "अर्थव्यवस्था",
                 "आईपीओ"]),
    ("Science & Tech", ["artificial intelligence", " ai ", "spacex", "satellite",
                        "smartphone", "iphone", "android", " chip", "software",
                        "startup", " 6g", " 5g", "तकनीक", "सैटेलाइट", "स्मार्टफोन"]),
    ("Health", ["hospital", "disease", "virus", " flu", "covid", "cancer", "vaccine",
                "nipah", "outbreak", "अस्पताल", "बीमारी", "वायरस", "स्वास्थ्य", "कैंसर"]),
    ("Environment", ["monsoon", "climate", "el niño", "el nino", "heatwave",
                     "rainfall", "pollution", "flood", "cyclone", "weather", "drought",
                     "wildfire", "landslide", "avalanche", "glacier", "emission",
                     "मानसून", "बारिश", "जलवायु", "बाढ़", "मौसम", "प्रदूषण", "भूस्खलन"]),
    ("Crime & Law", ["court", "supreme court", "high court", " fir", "arrest", "murder",
                     " rape", "police", " jail", "verdict", "accused", " probe", " cbi",
                     " ed ", "convict", "अदालत", "कोर्ट", "गिरफ्तार", "हत्या",
                     "बलात्कार", "पुलिस", "जेल", "आरोपी"]),
    ("International", [" us ", "u.s.", "iran", "israel", "pakistan", "china", "russia",
                       "ukraine", "trump", "putin", "zelensky", "gaza", "hamas", "hormuz",
                       "foreign", "bangladesh", "nepal", "sri lanka", "maldives", "bhutan",
                       "myanmar", "afghanistan", "taliban", "syria", "lebanon", "yemen",
                       "turkey", "türkiye", "qatar", "saudi", "dubai", "uae", "egypt",
                       "venezuela", "brazil", "mexico", "canada", "australia", "japan",
                       "korea", "taiwan", "france", "germany", "italy", "spain", "britain",
                       " uk ", "u.k.", "london", "washington", "europe", "european union",
                       " eu ", "nato", "united nations", " un ", "palestine", "ceasefire",
                       "अमेरिका", "ईरान", "इजरायल", "पाकिस्तान", "चीन", "रूस", "ट्रंप",
                       "यूक्रेन", "अफ़ग़ानिस्तान", "बांग्लादेश", "श्रीलंका", "फ़िलिस्तीन"]),
    ("Politics", [" bjp", "congress", " tmc", "modi", "election", " mla", " mp ",
                  "parliament", "minister", " cm ", "party", " poll", " vote",
                  "rajya sabha", "lok sabha", "चुनाव", "मोदी", "कांग्रेस", "भाजपा",
                  "विधायक", "सांसद", "सरकार"]),
]


# Whole-word matching, so 'iran' can't fire inside 'aspirant' or 'us' inside 'campus'.
_TOPIC_RE = [
    (topic, re.compile(r"(?<!\w)(?:" + "|".join(re.escape(k.strip()) for k in kws) + r")(?!\w)", re.I))
    for topic, kws in _TOPIC_HINTS
]


# Tie-break order when two topics score equally. Foreign + specific topics beat
# generic ones (a "Modi visits Iran" headline reads as International, not Politics).
_TOPIC_PRIORITY = {"International": 9, "Sports": 8, "Entertainment": 7, "Health": 6,
                   "Science & Tech": 5, "Crime & Law": 4, "Economy": 3,
                   "Environment": 2, "Politics": 1}

def _guess_topic(text: str) -> str:
    """Best-effort topic from keywords. Scores every topic by how many distinct
    keyword hits it has and picks the strongest, breaking ties by priority - so a
    story that merely mentions 'market' in passing does not get filed under Economy."""
    t = text or ""
    scores = {}
    for topic, rx in _TOPIC_RE:
        n = len(rx.findall(t))
        if n:
            scores[topic] = n
    if not scores:
        return "Society"
    return max(scores, key=lambda k: (scores[k], _TOPIC_PRIORITY.get(k, 0)))


_INDIA_RE = re.compile(
    r"\b(india|indian|delhi|mumbai|kolkata|chennai|bengaluru|bangalore|hyderabad|"
    r"pune|ahmedabad|jaipur|lucknow|patna|bhopal|nagpur|surat|indore|kanpur|noida|"
    r"gurugram|gurgaon|modi|rahul gandhi|kejriwal|amit shah|\bbjp\b|congress party|"
    r"\brss\b|lok sabha|rajya sabha|nirmala sitharaman|supreme court of india|"
    r"\brbi\b|sensex|nifty|rupee|\bgst\b|aadhaar|\bupi\b|isro|\bcbi\b|"
    r"uttar pradesh|maharashtra|\bbihar\b|west bengal|tamil nadu|karnataka|kerala|"
    r"gujarat|rajasthan|punjab|haryana|telangana|odisha|assam|jharkhand|chhattisgarh|"
    r"uttarakhand|himachal|kashmir|ayodhya|amarnath|"
    r"andhra|arunachal|manipur|meghalaya|mizoram|nagaland|sikkim|tripura|\bgoa\b|"
    r"ladakh|puducherry|new delhi|enforcement directorate|\bdri\b|\bnia\b|\bsebi\b|"
    r"adani|ambani|reliance|tata|infosys|\biit\b|\baiims\b|"
    r"visakhapatnam|vizag|vijayawada|agra|varanasi|amritsar|chandigarh|kochi|"
    r"coimbatore|madurai|guwahati|bhubaneswar|ranchi|raipur|dehradun|srinagar|"
    r"thiruvananthapuram|taj mahal|\bganga\b|himalaya)\b"
    r"|भारत|दिल्ली|मुंबई|मोदी|संसद|कांग्रेस|भाजपा|रुपय|उत्तर प्रदेश|बिहार|कश्मीर",
    re.IGNORECASE)
_FOREIGN_RE = re.compile(
    r"\b(united states|u\.s\.|america|washington|white house|trump|biden|iran|israel|"
    r"gaza|palestine|hamas|russia|ukraine|putin|zelensky|china|beijing|taiwan|pakistan|"
    r"islamabad|afghanistan|taliban|syria|lebanon|yemen|turkey|türkiye|saudi|qatar|"
    r"dubai|\buae\b|egypt|venezuela|brazil|mexico|canada|australia|japan|tokyo|korea|"
    r"france|paris|germany|berlin|italy|spain|britain|\buk\b|london|europe|"
    r"european union|\beu\b|nato|united nations|"
    r"thailand|vietnam|indonesia|malaysia|philippines|singapore|greenland|denmark|"
    r"sweden|norway|finland|poland|greece|netherlands|belgium|switzerland|argentina|"
    r"nigeria|kenya|ethiopia|south africa|kyiv|moscow|\bgaza\b|west bank)\b",
    re.IGNORECASE)


def _guess_region(text: str) -> str:
    """India vs World. India-relevant stories (including India + a foreign country,
    e.g. an India-US trade deal) count as India; only stories with no India angle and
    a clear foreign focus are World. Defaults to India for this India-first platform."""
    t = text or ""
    if _INDIA_RE.search(t):
        return "India"
    if _FOREIGN_RE.search(t):
        return "World"
    return "India"


_ECHO_QUOTE_TRANS = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"',
                                    "–": "-", "—": "-"})
_ECHO_LEADING_SEP_RE = re.compile(r"^[\s|:\-–—]+")


def _normalize_echo_text(s):
    s = (s or "").translate(_ECHO_QUOTE_TRANS).lower().strip()
    s = re.sub(r"\s+", " ", s)
    return re.sub(r"[.…]+$", "", s).strip()


def is_title_echo(summary, title, max_suffix_chars=30):
    """Conservative title-echo detector (2026-09-24 story-quality campaign): true
    only when `summary` IS the title (allowing for curly-quote/dash/case/whitespace/
    trailing-punctuation differences), or the title plus a short trailing separator
    + publisher fragment - the standard RSS-aggregator artifact ("<title> | AP News",
    "<title> apnews.com", "<title> - Source Daily", "<title>, DNA India"). A summary
    that continues past the title with more than `max_suffix_chars` of anything is
    NEVER an echo, even if it happens to start with the exact title text - real
    prose that leads with (a paraphrase of) the headline before adding substance
    must not be discarded just because it shares words with it. This is checked by
    LENGTH of the remainder, never by matching specific outlet names/domains, so it
    generalises to outlets never seen before."""
    if not summary or not title:
        return False
    ns, nt = _normalize_echo_text(summary), _normalize_echo_text(title)
    if not nt:
        return False
    if ns == nt:
        return True
    if not ns.startswith(nt):
        return False
    rest = _ECHO_LEADING_SEP_RE.sub("", ns[len(nt):]).strip()
    return len(rest) <= max_suffix_chars


def _usable_article_text(article):
    """A member article's summary, if (and only if) it looks like genuine prose
    rather than a title-echo/RSS artifact, and clears MIN_USABLE_CHARS. Pure,
    deterministic. The one shared building block for "which article should we
    quote" (_representative()) and "is there enough evidence to publish at all"
    (compute_evidence_status()) - both ask the same underlying question, so they
    must never disagree about what counts as real text."""
    summary = (article.get("summary") or "").strip()
    if not summary or is_title_echo(summary, article.get("title") or ""):
        return ""
    return summary if len(summary) >= MIN_USABLE_CHARS else ""


def _representative(rows):
    """Pick the most usable article: prefer a center outlet WITH real, usable
    summary text to quote (least framing), then whichever has the most usable
    text. Falls back to the full row set (ranked by raw summary length, the
    original behaviour) only when NO row has anything usable at all - so a
    title-echo/RSS-artifact summary can never outrank real prose just because
    it happens to be longer as raw text (event #23887/#23755: an outlet's
    "<title> apnews.com"-style artifact was longer, in raw characters, than
    a real analytical sentence sitting in the very same cluster).

    Phase 30C-F: real event #18165 ("Fire breaks out at Maharashtra Asian
    Hospital") had exactly one English center-lean outlet (Times of India),
    whose summary field was empty - while a real Left outlet (The Hindu, 52
    chars) and a real Right outlet (Republic World, 122 chars) both had usable
    text. The old code always committed to the center slice once it was
    non-empty, `max()` of a single empty-summary item still returns that
    item, and _extractive_raw() then had nothing to quote - a published event
    with content_complete=True and a blank body. Requiring the center
    candidate to actually HAVE summary text (falling back to ALL rows, still
    ranked by summary length, when it doesn't) fixes this specific case
    without changing the center-preference policy for the normal case where a
    center outlet does have real text."""
    if not rows:
        return None
    usable_rows = [r for r in rows if _usable_article_text(r)]
    pool = usable_rows or rows
    center = [r for r in pool if lean_of(r["source"]) == "center" and (r.get("summary") or "").strip()]

    def _rank_len(r):
        return len(_usable_article_text(r)) or len(r.get("summary") or "")

    return max(center or pool, key=_rank_len)


def _extractive_raw(articles):
    """Build a `raw`-shaped dict WITHOUT an LLM: use a real representative
    headline + lead sentence per language. Honest (a genuine outlet headline,
    attributed via the source list) and guarantees every card is readable. Used
    for the long-tail tier and as the fallback when the LLM is unavailable."""
    en = [a for a in articles if a.get("language") == "en"]
    hi = [a for a in articles if a.get("language") == "hi"]
    en_rep, hi_rep = _representative(en), _representative(hi)
    base = en_rep or hi_rep or articles[0]
    topic_text = " ".join(a.get("title", "") for a in articles)
    # mirror across languages when one side is absent, so neither UI language is blank
    en_title = (en_rep or base).get("title", "")
    hi_title = (hi_rep or base).get("title", "")
    en_sum = _first_sentences((en_rep or base).get("summary") or "")
    hi_sum = _first_sentences((hi_rep or base).get("summary") or "")
    # Phase 30C-F: last-resort fallback when NO member article in a language has
    # any summary/description text at all (a real, if uncommon, RSS-feed gap -
    # confirmed via production events with zero-length summary on every member
    # article). Falls back to the article's own real headline rather than ever
    # publishing a blank body - never invented prose, just the same title text
    # already trusted enough to be the headline (and already the same pattern
    # some outlets' own RSS feeds produce when they have no separate excerpt).
    if not en_sum and en_title:
        en_sum = en_title
    if not hi_sum and hi_title:
        hi_sum = hi_title
    return {
        "title": en_title,
        "summary": en_sum,
        "summary_points": [],
        "title_hi": hi_title,
        "summary_hi": hi_sum,
        "summary_points_hi": [],
        "topic": _guess_topic(topic_text),
        "summary_method": "extractive",
    }


def _run_summaries(rows_list, workers, backend=None, dispatch_fn=None):
    """Summarise several article-groups and return analyses IN THE SAME ORDER.
    For a network backend a thread pool runs the slow LLM calls concurrently; each
    group still falls back to an extractive summary on failure, so one bad call
    never sinks the batch.

    Phase 30C-N: dispatch_fn is an optional per-event override - when given, it
    replaces the single fixed `analyze_event(rows, backend=backend)` call with a
    caller-supplied decision (see _dispatch_unified() below). Every existing
    caller passes dispatch_fn=None (the default), so this is purely additive -
    hybrid/pool/gemini/ollama backends behave byte-for-byte as before."""
    def one(rows):
        try:
            if dispatch_fn is not None:
                return dispatch_fn(rows)
            return analyze_event(rows, backend=backend)      # self-falls-back inside
        except Exception:
            return postprocess(_extractive_raw(rows), rows)
    if workers > 1 and len(rows_list) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=workers) as ex:
            return list(ex.map(one, rows_list))              # ex.map preserves order
    return [one(r) for r in rows_list]


# ---------------------- Phase 30C-N: unified multi-provider dispatch ----------------------
# Opt-in ONLY via LLM_BACKEND=="unified" - a NEW, separate backend value nothing in
# production config (.env, refresh_scheduled.bat, reframe_scheduled.bat) currently
# selects. hybrid/pool/gemini/ollama are completely untouched by everything below.
#
# Phase 30C-M-C established Ollama Cloud exposes NO rate-limit/quota/usage telemetry
# (no header, no documented number) - it cannot be safely modeled as a capacity-aware
# ProviderCapacity member the way Groq's real 429-body-derived limiter is. It CAN be
# safely modeled as a FIXED, bounded lane: a hard cap on total assignments this run
# (not just concurrency, since we have no way to reason about remaining capacity
# otherwise) plus a concurrency cap of 1 (the Ollama Free plan's documented "1
# concurrent request" limit). Both numbers come directly from the SAME
# LLM_LOCAL_BUDGET/Free-plan facts already established in Phase 30C-M-A/B/C -
# nothing here is a new guess.

OLLAMA_MAX_CONCURRENT = 1   # Ollama Cloud Free plan: "1 concurrent request" (documented, not invented)


class _FixedBudgetLane:
    """A bounded, NON-capacity-aware provider lane (Ollama today - see module
    comment above for why it can't be a real ProviderCapacity member yet).
    Tracks a hard cap on TOTAL assignments for the run, decremented on every
    ACQUIRE (attempt), not on success - conservative on purpose, since an
    Ollama failure still consumed one of our unknown-sized free allocation's
    requests. Thread-safe; deliberately much simpler than _RateLimiter in
    ai_providers.py (no token estimate, no sliding window, no cooldown) -
    there is no telemetry to base any of that on."""

    def __init__(self, max_assignments, max_concurrent):
        self._lock = threading.Lock()
        self._remaining = max_assignments
        self._sem = threading.Semaphore(max_concurrent)

    def try_acquire(self):
        """Non-blocking: returns False immediately if the budget is exhausted
        or the single concurrency slot is already in use - callers fall
        through to the capacity-aware pool instead of waiting."""
        with self._lock:
            if self._remaining <= 0:
                return False
            if not self._sem.acquire(blocking=False):
                return False
            self._remaining -= 1
            return True

    def release(self):
        self._sem.release()


_OLLAMA_LANE = _FixedBudgetLane(max_assignments=LLM_LOCAL_BUDGET, max_concurrent=OLLAMA_MAX_CONCURRENT)


def _dispatch_unified(rows):
    """Per-event provider assignment for LLM_BACKEND=="unified" (Phase 30C-N).

    Normal case: ONE event -> ONE provider attempt. Tries the bounded Ollama
    lane first (while budget/concurrency allow); if Ollama succeeds
    (summary_method=="llm"), that result is used directly - the capacity-
    aware pool (Groq/Gemini via ai_providers.pool_generate(), unmodified) is
    never touched for that event. If Ollama's lane is unavailable (budget
    exhausted or its one concurrent slot busy) OR Ollama itself failed to
    produce an LLM result, this is the ONE bounded "eligible alternate" retry
    Phase 30C-N's design calls for - never a third attempt, never simultaneous
    multi-provider fan-out. The pool's own existing internal fallback (Groq
    -> Gemini -> extractive) is what ultimately protects this second attempt;
    analyze_event() itself is completely unmodified either way."""
    if _OLLAMA_LANE.try_acquire():
        try:
            result = analyze_event(rows, backend="ollama")
        finally:
            _OLLAMA_LANE.release()
        if result.get("summary_method") == "llm":
            return result
    return analyze_event(rows, backend="pool")


# ---------------------- Phase 30C-P: bounded multi-round work queue ----------------------
# Opt-in ONLY via LLM_BACKEND=="rounds" - a NEW, separate backend value nothing in
# production config (.env, refresh_scheduled.bat, reframe_scheduled.bat) currently
# selects. hybrid/pool/gemini/ollama/unified are completely untouched by everything
# below. This is the Phase 30C-P/P-REVIEW design: the core correction from "unified"
# is that there is NEVER a same-round provider fallback here - Ollama failing (an
# actual attempted-and-failed call, not merely a busy/exhausted lane) does NOT fall
# through to the pool within the same round the way _dispatch_unified() above does;
# it becomes RETRYABLE_FAILURE and waits for round 2. See _dispatch_one()'s docstring
# for the one deliberate exception (a non-blocking try_acquire() failure is a
# SELECTION outcome, not an attempt, so picking a pool provider in that same call is
# choosing pool as THE one provider for the round, not a fallback-after-failure).

MAX_ROUNDS = 3


class _WorkItem:
    """In-memory only for the life of one analyze.py run - never persisted, never
    given a DB event id during dispatch (that still happens only in main()'s
    existing single-threaded insert_event() loop, unchanged). `index` is a stable
    in-run identity (position in the original rows_by_rank[:n_llm] slice), used
    only for telemetry - never written anywhere."""

    __slots__ = ("index", "rows", "tried_providers", "attempts", "result")

    def __init__(self, index, rows):
        self.index = index
        self.rows = rows
        self.tried_providers = set()   # provider names ACTUALLY attempted this generation
        self.attempts = []             # [{"round":, "provider":, "result":, "failure_class":}]
        self.result = None             # final analysis dict, set only on SUCCEEDED


def _classify_failure(exc) -> str:
    """Best-effort, OBSERVABILITY-ONLY classification (Phase 30C-P Section 20 -
    this does NOT create a new provider-health policy; ProviderCapacity's own
    classification inside chat_with_provider()/pool_generate() is completely
    unaffected by this function). 'provider' for anything that looks like an
    HTTP/connectivity failure (the same shape of markers ai_providers.py's own
    health classifier already looks for, for consistency); 'event' for
    everything else (malformed JSON, empty output, generic title - the provider
    responded, the content just wasn't usable)."""
    text = str(exc)
    markers = ("429", "500", "502", "503", "529", "401", "403", "404",
               "RESOURCE_EXHAUSTED", "UNAVAILABLE", "timeout", "connection",
               "Could not reach Ollama")
    return "provider" if any(m in text for m in markers) else "event"


def _round_1_or_2_provider(item):
    """Ollama first, if untried by this item AND its lane is currently
    acquirable; otherwise exactly one untried pool provider from the EXISTING
    health/capacity ranking (ai_providers._pick_providers_in_order(), unchanged -
    no new ranking algorithm, no weights, no percentages). Returns
    (provider_name, provider_dict_or_None) - provider_dict is None for "ollama"
    (its backend string is the literal "ollama", unchanged from every earlier
    phase); returns (None, None) if nothing is eligible at all this round.

    A try_acquire()==False is a SELECTION outcome, not a failed attempt (Section
    4): no HTTP call happened, so "ollama" is never added to tried_providers for
    that reason, and picking a pool provider in the SAME call is simply which
    ONE provider this round chose - not a fallback."""
    if "ollama" not in item.tried_providers and _OLLAMA_LANE.try_acquire():
        return "ollama", None
    from ai_providers import _pick_providers_in_order, active_providers
    ranked = _pick_providers_in_order(active_providers())
    untried = [p for p in ranked if p["name"] not in item.tried_providers]
    if untried:
        return untried[0]["name"], untried[0]
    return None, None


def _round_3_provider(item):
    """Round 3 only: identical selection to rounds 1-2 first (including Ollama,
    if it's somehow still untried and acquirable); if nothing untried remains at
    all, allow exactly ONE repeat of a previously-tried POOL provider - never
    Ollama (its scarce budget is never spent on a repeat; ai_providers.PROVIDERS
    never contains an "ollama" entry, so `ranked` below can't select it either
    way)."""
    label, provider = _round_1_or_2_provider(item)
    if label is not None:
        return label, provider
    from ai_providers import _pick_providers_in_order, active_providers
    ranked = _pick_providers_in_order(active_providers())
    if ranked:
        return ranked[0]["name"], ranked[0]   # best-ranked pool provider, even if already tried
    return None, None


def _dispatch_one(item, round_no):
    """Runs on one worker thread inside _run_generation_rounds()'s per-round
    executor. Exactly ONE provider is attempted for `item` this round - the
    critical Phase 30C-P-REVIEW invariant: no fallback within this call, in
    either direction (no Ollama->pool, no Groq->Gemini). A failure returns
    RETRYABLE_FAILURE; the NEXT round (not this call) is what tries something
    else."""
    if round_no >= MAX_ROUNDS:
        label, provider = _round_3_provider(item)
    else:
        label, provider = _round_1_or_2_provider(item)

    if label is None:
        return "RETRYABLE_FAILURE"   # nothing eligible at all this round

    captured = []
    on_failure = captured.append

    if label == "ollama":
        try:
            result = analyze_event(item.rows, backend="ollama", on_failure=on_failure)
        finally:
            _OLLAMA_LANE.release()
    else:
        result = analyze_event(item.rows, backend=provider, on_failure=on_failure)

    item.tried_providers.add(label)   # ANY attempt - success or failure - marks it tried
    if result.get("summary_method") == "llm":
        item.result = result
        item.attempts.append({"round": round_no, "provider": label,
                               "result": "success", "failure_class": None})
        return "SUCCEEDED"
    failure_class = _classify_failure(captured[0]) if captured else "event"
    item.attempts.append({"round": round_no, "provider": label,
                           "result": "failure", "failure_class": failure_class})
    return "RETRYABLE_FAILURE"


class _RoundTelemetry:
    """Phase 30C-P2: aggregate, run-level counters ONLY - never a per-event log
    (Section 6/23). Mutated exclusively from the single-threaded round
    orchestrator, between rounds, after each round's executor has already fully
    joined - unlike ProviderCapacity, there is no concurrent access to this
    object to guard against, so it deliberately carries no lock (Section 26)."""

    def __init__(self):
        self.per_round = {}          # round_no -> {provider_name: {"success":, "failure":}}
        self.failure_classes = {}    # "<provider> <class>" -> count
        self.succeeded = 0
        self.extractive = 0

    def record_round(self, round_no, items, outcomes):
        bucket = self.per_round.setdefault(round_no, {})
        for item, outcome in zip(items, outcomes):
            if not item.attempts or item.attempts[-1]["round"] != round_no:
                continue    # item had no eligible provider this round at all
            att = item.attempts[-1]
            stats = bucket.setdefault(att["provider"], {"success": 0, "failure": 0})
            stats["success" if att["result"] == "success" else "failure"] += 1
            if att["result"] == "failure":
                key = f"{att['provider']} {att['failure_class']}"
                self.failure_classes[key] = self.failure_classes.get(key, 0) + 1

    def finalize(self, succeeded_count, extractive_count):
        self.succeeded = succeeded_count
        self.extractive = extractive_count

    def summary_lines(self):
        lines = [f"Events attempted: {self.succeeded + self.extractive}", ""]
        for round_no in sorted(self.per_round):
            lines.append(f"Round {round_no}:")
            for name, stats in self.per_round[round_no].items():
                lines.append(f"  {name}: {stats['success'] + stats['failure']} "
                             f"({stats['success']} success, {stats['failure']} fail)")
        lines.append("")
        lines.append(f"Succeeded: {self.succeeded}   Extractive fallback: {self.extractive}")
        if self.failure_classes:
            lines.append("")
            lines.append("Provider/failure breakdown:")
            for key in sorted(self.failure_classes):
                lines.append(f"  {key}: {self.failure_classes[key]}")
        return lines


def _run_generation_rounds(work_items, telemetry=None):
    """The round orchestrator. Sequential, hard-barriered rounds: round N+1's
    ThreadPoolExecutor is never CREATED until round N's has fully joined (the
    `with` block blocks on __exit__ until every submitted call returns), so a
    round-2 attempt on any item can never run concurrently with a round-1
    attempt on any item - this is what makes "no same-round fallback" also mean
    "no cross-round overlap". Successes leave `queue` permanently (never
    reconsidered); only RETRYABLE_FAILURE items carry into the next round.
    Returns whatever remains after MAX_ROUNDS - those are EXHAUSTED; the caller
    applies the existing extractive fallback exactly as every other backend
    already does for a failed analyze_event()."""
    queue = list(work_items)
    for round_no in range(1, MAX_ROUNDS + 1):
        if not queue:
            break
        if LLM_CONCURRENCY > 1 and len(queue) > 1:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=LLM_CONCURRENCY) as ex:
                outcomes = list(ex.map(lambda it: _dispatch_one(it, round_no), queue))
        else:
            outcomes = [_dispatch_one(it, round_no) for it in queue]
        if telemetry is not None:
            try:
                telemetry.record_round(round_no, queue, outcomes)
            except Exception:
                pass   # observability must never break dispatch (Section 24)
        queue = [it for it, outcome in zip(queue, outcomes) if outcome == "RETRYABLE_FAILURE"]
    return queue


# Paksh 7B (F2): retry-observability counters ONLY - never persisted, never part of
# the returned analysis dict, never affects content_complete/publication. Purely a
# module-level tally so a run's stdout summary can report retry economics without
# reconstructing them from individual event log lines. analyze_event() runs on up to
# LLM_CONCURRENCY worker threads (see _run_summaries()'s ThreadPoolExecutor above),
# so every increment goes through this lock - an unguarded dict += under threads can
# silently lose updates. reset_retry_stats() must be called once at the start of each
# top-level run (analyze.py/reframe.py main()); the counters are module-level state
# and would otherwise leak between runs sharing a process.
_RETRY_STATS_LOCK = threading.Lock()
_RETRY_STATS = {
    "first_pass_complete": 0,   # first postprocess() was already content_complete=True
    "retry_attempted": 0,       # first result incomplete -> execution entered the retry call
    "retry_rescued": 0,         # retry (or the kept first result) ended up content_complete=True
    "retry_not_rescued": 0,     # retry call completed (no exception) but result stayed incomplete
    "retry_failed": 0,          # the retry call itself raised; first attempt's result was kept
}


def reset_retry_stats():
    """Zero the retry-observability counters. Call once at the start of each
    top-level run (analyze.py::main() / reframe.py::main()) - see the block
    comment above _RETRY_STATS for why this matters."""
    with _RETRY_STATS_LOCK:
        for k in _RETRY_STATS:
            _RETRY_STATS[k] = 0


def get_retry_stats() -> dict:
    """A point-in-time snapshot copy, safe to read/print after a run completes."""
    with _RETRY_STATS_LOCK:
        return dict(_RETRY_STATS)


def _record_retry_stat(key: str):
    with _RETRY_STATS_LOCK:
        _RETRY_STATS[key] += 1


try:
    import summary_cache
except Exception:
    summary_cache = None   # narrow, additive optimization - its total absence must never break analysis


def _resolved_backend_tier(backend):
    """The summary_cache model-tier string for this call, or None if out of its
    narrow cacheable scope (see summary_cache.py's docstring - "gemini"/"ollama"
    only for now, not "pool"/"unified"/"rounds"/a specific provider dict).
    Mirrors _generate()'s own `backend or LLM_BACKEND` resolution without
    duplicating any of its actual dispatch logic."""
    if summary_cache is None:
        return None
    resolved = backend or LLM_BACKEND
    if resolved == "gemini":
        return summary_cache.tier_for("gemini", gemini_model=GEMINI_MODEL)
    if resolved == "ollama":
        return summary_cache.tier_for("ollama", ollama_model=OLLAMA_MODEL)
    return None


def _is_billed_backend(backend):
    """True for anything that spends real money per call (gemini/pool/unified/
    rounds/a specific paid provider dict) - False only for "ollama" (free,
    local). Used by _call_json_cached() below to decide the retry budget; NOT
    used by summary_cache (which has its own, separately-scoped tier check)."""
    resolved = backend or LLM_BACKEND
    if isinstance(resolved, dict):
        return True
    return resolved != "ollama"


def _call_json_cached(prompt, backend):
    """_call_json(), transparently reusing a cached RAW result for the exact
    same rendered prompt + model (2026-09-25 LLM cost campaign - see
    summary_cache.py). Only the raw model output is ever cached; the caller
    (analyze_event(), below) always runs postprocess() fresh on whatever this
    returns, cached or not, so content_complete/evidence_status are always
    recomputed from CURRENT logic - a cache hit can never shortcut the
    evidence gate. Only a call that reaches this function's own `return raw`
    (i.e. one _call_json() didn't raise on) is ever stored - an exception
    propagates exactly as it did before this function existed, and nothing is
    cached for it.

    Phase 4 (retry-budget unification, 2026-09-25): for a BILLED backend,
    _call_json()'s own internal same-prompt retry (its `retries` param,
    default 1 - a second paid call on ANY non-RuntimeError exception, e.g. a
    malformed-JSON hiccup) is turned OFF (retries=0) here. That layer's own
    value was never separately measured anywhere in Paksh's logs - unlike
    analyze_event()'s OWN framing-completeness retry one level up, which real
    production data shows rescues 30-63% of the events that need it (see the
    2026-09-25 cost-audit report). Relying on analyze_event()'s outer retry as
    the sole "second attempt" bounds every billed event at exactly 2 real
    model calls total (1 first attempt + at most 1 framing retry), matching
    this campaign's MAX_BILLED_LLM_ATTEMPTS_PER_EVENT=2 rule, without touching
    the one retry layer with measured rescue value. Ollama (free) keeps its
    original retries=1 - there is no cost reason to change it, and this
    change must never make local analysis LESS resilient than before.

    Gap found and closed during incident recovery (2026-09-25): retries=0
    only bounds THIS function's own loop - backend=="pool" internally fans out
    across multiple providers inside pool_generate() (see ai_providers.py),
    which was NOT bounded by retries=0 at all. max_billed_attempts=1 is now
    passed through on every call (a no-op for "gemini"/"ollama"/a dict/other
    backends - only pool_generate() reads it): a free-tier provider (Groq) is
    still tried without limit, but at most ONE attempt against a "billed"
    provider (Gemini) is made per call to this function - so across
    analyze_event()'s 2 outer calls, at most 2 billed attempts total occur
    even when backend=="pool", matching backend=="gemini"'s already-exact
    ceiling instead of only approximating it."""
    tier = _resolved_backend_tier(backend)
    fp = None
    if tier is not None:
        fp = summary_cache.fingerprint(prompt, tier)
        cached = summary_cache.get(fp)
        if cached is not None:
            return cached
    retries = 0 if _is_billed_backend(backend) else 1
    raw = _call_json(prompt, retries=retries, backend=backend, max_billed_attempts=1)
    if fp is not None:
        summary_cache.put(fp, raw, tier)
    return raw


def analyze_event(articles, backend=None, on_failure=None, pdi_payload=None) -> dict:
    """Never raises. Tries the LLM for a neutral bilingual brief; if the model is
    unavailable or returns nothing usable, falls back to an extractive headline
    so the event still renders (coverage + bias bar are unaffected either way).

    pdi_payload: OPTIONAL pdi.StoryPDI (final PDI campaign) - formatted here via
    pdi.format_payload_for_analyze() and passed to build_prompt() as supplementary,
    clearly-labeled discourse context (see that function's own docstring for exactly
    what it may and may not do to the output). None (the default; every existing
    caller passes nothing, same convention as on_failure above) reproduces this
    function's prior behavior exactly. Formatting is wrapped in try/except so that
    ANY problem on the PDI side - pdi.py missing, a malformed payload, whatever -
    degrades to "no PDI context" rather than breaking article generation; PDI
    failure must never become article-generation failure (Part 1 invariant #19).

    Phase 30C-P: on_failure, if given, is called with the caught exception ONLY
    when the FIRST attempt fails outright (the event becomes extractive) - never
    for the framing-retry path, since a content_complete=False "llm" result is
    NOT a round failure (see analyze.py's _dispatch_one). Purely additive for the
    round orchestrator's OWN best-effort failure-class observability (Section 20/
    24 of the 30C-P brief: never affects control flow); every existing caller
    (reframe.py, backfill.py, the hybrid/unified/pool/gemini/ollama backends)
    passes nothing, so their behavior is completely unchanged. A bug in the
    callback itself is swallowed - observability must never break dispatch.

    Paksh 7B: if the LLM succeeds but the result comes back with a covered side
    missing framing (content_complete is False), makes exactly ONE additional
    attempt before accepting the result - not a loop, no fabricated framing. This
    reduces how often a new event enters the backlog reframe.py would otherwise
    have to repair later. If the retry doesn't help, the first attempt's result
    is kept as-is; content_complete stays False and the publication gate (not
    this function) is what keeps the event from being shown, rather than it
    silently passing as complete.

    Paksh 7B (retry region fix): the retry's prompt is the SAME as the first
    attempt except that, by the retry, the first attempt's resolved region is
    now known and is passed to build_prompt() - so a World story's international
    outlet with a known underlying lean is correctly shown as a voting owner on
    the retry (it can't be on the first attempt, since region is the model's OWN
    output there - see build_prompt()'s and lean_of()'s docstrings). Everything
    else about the retry - no loop, no invented framing - is unchanged."""
    pdi_context = None
    if pdi_payload is not None:
        try:
            from pdi import format_payload_for_analyze
            pdi_context = format_payload_for_analyze(pdi_payload)
        except Exception:
            pdi_context = None   # non-fatal by construction - see docstring above

    try:
        raw = _call_json_cached(build_prompt(articles, pdi_context=pdi_context), backend=backend)
        if not (raw.get("title") or raw.get("summary")):
            raise ValueError("empty model output")
        if _looks_generic(raw.get("title", "")):
            raise ValueError("generic placeholder title")
    except Exception as e:
        print(f"    summary -> extractive fallback ({e})")
        timings.rejected(e)
        if on_failure is not None:
            try:
                on_failure(e)
            except Exception:
                pass   # observability must never break dispatch (Phase 30C-P Section 24)
        return postprocess(_extractive_raw(articles), articles)

    result = postprocess(raw, articles)
    if result["content_complete"]:
        _record_retry_stat("first_pass_complete")
    else:
        _record_retry_stat("retry_attempted")
        timings.retry_reason(result, compute_content_complete)
        try:
            retry_raw = _call_json_cached(build_prompt(articles, region=result.get("region"), pdi_context=pdi_context), backend=backend)
            if (retry_raw.get("title") or retry_raw.get("summary")) and not _looks_generic(retry_raw.get("title", "")):
                # The retry's outlet labels and owner counts were built for the region the FIRST attempt
                # resolved, so its counts must use that same region. Left free, the model sometimes
                # re-classifies a World story as India on the retry: its international outlets then stop
                # voting, the story has no voting side, and it can never publish (measured on a canary:
                # 3 of 45 World stories, up from 1 without the label fix). Region is unchanged everywhere else.
                if result.get("region") in ("India", "World"):
                    retry_raw["region"] = result["region"]
                result = postprocess(retry_raw, articles)
            _record_retry_stat("retry_rescued" if result["content_complete"] else "retry_not_rescued")
        except Exception as e:
            print(f"    framing retry failed, keeping first attempt ({e})")
            _record_retry_stat("retry_failed")
    return result


# ------------------------------ entrypoint ------------------------------

def recount_event(event_id, resummarise=False):
    """Re-derive a merged event's coverage/bias/sources from its (now larger) member
    set. Cheap arithmetic by default (reuses postprocess); optional LLM re-summary."""
    rows = get_event_articles(event_id)
    if not rows:
        return
    analysis = None
    if resummarise:
        try:
            analysis = analyze_event(rows)
        except Exception:
            analysis = None
        # 2026-10-14 guard: analyze_event() swallows LLM failures and returns an extractive
        # analysis, which used to overwrite a good LLM brief (events 27193/27268). Only a
        # stored summary_method of exactly "llm" is protected; missing/unknown metadata is
        # treated as unknown and NOT blocked (an extractive result may replace it).
        if analysis is not None and analysis.get("summary_method") == "extractive":
            if (get_event(event_id) or {}).get("summary_method") == "llm":
                analysis = None
    if analysis is None:                      # keep the existing brief, recount the rest
        existing = get_event(event_id) or {}
        raw = {k: existing.get(k) for k in (
            "title", "summary", "summary_points", "title_hi", "summary_hi",
            "summary_points_hi", "framing", "framing_hi", "topic", "region",
            "summary_method")}
        analysis = postprocess(raw, rows)
    update_event(event_id, analysis, bump_created=True)


def _topic_mismatch_veto(cluster_detail, event, articles_by_id, sim):
    """Paksh 10: post-match topic-consistency veto for the cross-cycle merge.

    Investigation (Phase 10 forensic report) found match_clusters_to_events()'s
    embedding+keyword gate can, over many cross-cycle merges, glue a genuinely
    different-topic cluster into an existing event when the two share a magnet
    keyword or template-similar phrasing (confirmed: event #13344, "Manitoba and
    Minnesota Weather Updates", absorbed unrelated ABC Australia politics/court
    articles this way). Topic - unlike region - is available on the EXISTING
    event (already LLM/heuristic-classified) but never on the brand-new cluster
    (which has no analysis yet); the cheapest available signal for the cluster
    side is analyze.py's own _guess_topic() heuristic, reused read-only here.

    This is intentionally NOT a hard "topic must match" gate (see the Phase 10
    report's design rationale): it only fires when ALL of the following hold,
    so it narrows an already-passed match rather than replacing the existing
    similarity/keyword logic:
      - the event's own stored topic is a real, non-legacy TOPICS value
      - the cheap heuristic guess for the cluster is NOT its own no-signal
        default ("Society" - see _guess_topic()'s docstring), i.e. it found a
        real keyword signal, not just an absence of one
      - the guess actually disagrees with the event's topic
      - the match's own centroid similarity is BELOW HIGH_SIM - an extremely
        confident semantic match is trusted over a cheap regex guess (Phase 10
        report's "extreme-similarity exception"), so genuinely continuing
        stories are never blocked by this guard.
    Region was investigated too (Phase 10 report) but found unreliable as a
    veto signal on the 3 known bleed events (_guess_region() defaults to
    "India" whenever neither its India nor foreign pattern matches, and shares
    real false-positive risk via ambiguous acronyms like "GST") - deliberately
    NOT used as an independent veto trigger, only topic is."""
    event_topic = event.get("topic")
    if event_topic not in TOPICS:
        return False                      # missing/legacy event topic - nothing to compare
    if sim >= cluster.HIGH_SIM:
        return False                      # extreme-similarity exception
    ids = cluster_detail.get("ids") or []
    text = " ".join(_text_of_by_id(i, articles_by_id) for i in ids if i in articles_by_id)
    if not text.strip():
        return False
    guessed = _guess_topic(text)
    if guessed == "Society":
        return False                      # heuristic's own no-signal default - not confident
    return guessed != event_topic


def _text_of_by_id(article_id, articles_by_id):
    a = articles_by_id.get(article_id)
    return f"{a.get('title', '')} {(a.get('summary') or '')}" if a else ""


# Phase 28/28B: recurring political/geographic entity terms that, ALONE, do not
# establish that a cross-cycle merge candidate is the SAME INCIDENT as the
# target event - only that it involves the same recurring actor/place, which
# recurs across many distinct real incidents. Direct evidence: event #17289
# ("BJP Criticizes Punjab AAP Govt Over Employee Protests") cross-cycle-merged
# with a completely unrelated later incident (Raghav Chadha's name removed
# from Punjab's draft voter rolls) because the only two shared merge_keywords()
# were "punjab" and "aap" - meeting XMERGE_MIN_SHARED=2 on pure recurring-
# entity/location vocabulary, with no incident-specific word in common, at a
# real (measured, cached-embedding) centroid similarity of ~0.70-0.71 - well
# below HIGH_SIM (0.79). Deliberately NOT a general stopword list: this is
# consulted ONLY by _recurring_entity_only_veto() below, never by within-batch
# clustering, never by Phase 26C's _gating_keywords(), never by Storyline
# matching. Extend only with the same standard of direct evidence used here.
#
# Phase 30A: "telangana" added. Direct evidence: event #16667's real A->B
# cross-cycle merge (Phase 29C forensic report) shared merge_keywords()
# included "telangana" - not because either story was actually about
# Telangana, but because the SAME outlet ("Telangana Today") happened to
# cover both the unrelated CJP-protest and BCI/NALSAR incidents, leaking its
# own name into merge_keywords() (a real, narrow _OUTLET_KW gap - see
# _PROCEDURAL_OVERLAP_KW's docstring below for why the fix sits here rather
# than in _OUTLET_KW). "telangana" is a real Indian state name - structurally
# the same category "punjab" already occupies here - so a future genuine
# Telangana-state story keeps exactly the same protection Punjab gets: this
# single recurring word is never enough, alone, to prove incident identity.
_RECURRING_ENTITY_KW = {"punjab", "aap", "telangana"}


# Phase 30A: generic legal/judicial-procedure words that, like
# _RECURRING_ENTITY_KW's political/geographic entities, recur across countless
# UNRELATED Supreme-Court/legal-process stories and therefore cannot by
# themselves establish that a cross-cycle merge candidate is the SAME INCIDENT
# as the target event. Direct evidence: Phase 29C's forensic reconstruction of
# event #16667 found _recurring_entity_only_veto() alone insufficient - the
# deployed Phase 28B code still accepted TWO real, separate false merges into
# that event, both admitted purely on this vocabulary class:
#   - C->A: an unrelated Delhi-riots/UAPA bail-plea story (Athar Khan) merged
#     into the CJP-protest-march event on shared merge_keywords() = {plea,
#     response, seeks} alone - real cached-embedding similarity ~0.73, well
#     below HIGH_SIM (0.79), zero incident-specific word in common.
#   - A->B: the SAME event later absorbed a completely unrelated BCI/NALSAR
#     law-student-discipline ruling on shared merge_keywords() = {against,
#     conduct, law, students, take} (+"telangana", handled above) - sim ~0.70.
#     This merge was ACTUALLY EXECUTED IN PRODUCTION by the deployed Phase 28B
#     code roughly 3 hours after its own deployment, proving this is an
#     active, not merely historical, gap.
# "law" and "students" are included here (not just verbs) on the same direct-
# evidence standard: both recur across many unrelated Crime & Law stories on
# their own (protest-FIR students, disciplined law students, school-reopening
# students are all "students"; "law" is comparably generic to "court"/
# "supreme", already excluded via _STOP for the same reason) - confirmed via a
# real regression check against event #14939 ("Law Students Protest BCI
# Chief... NALSAR Incident"), a genuine continuing story that ALSO shares
# "law"/"students" cross-cycle: removing them does not break that merge,
# because real continuing stories always carry additional genuine identity
# evidence (there: "bci", "nalsar", "chairman", "apologises") - confirming
# these two words were never load-bearing for legitimate continuity.
# Deliberately NOT merged into _GENERIC_KW (a different decision - within-
# batch clustering/display, see _gating_keywords()) and NOT a general
# stopword list: consulted ONLY by _generic_procedural_only_veto() below, for
# the cross-cycle merge path. Extend only with the same standard of direct
# evidence used here - a confirmed real cross-cycle bridge with zero
# incident-specific word in common, cross-checked against a real continuing
# story that already uses the same word(s).
_PROCEDURAL_OVERLAP_KW = {"seeks", "response", "plea", "against", "conduct", "take",
                          "law", "students"}


def _generic_procedural_only_veto(shared_merge_keywords, sim):
    """Phase 30A: cross-cycle-merge incident-identity veto, SECOND vocabulary
    class.

    _recurring_entity_only_veto() (Phase 28/28B, below) catches a cross-cycle
    merge whose only shared evidence is a recurring POLITICAL/GEOGRAPHIC
    entity. It does not, and was never designed to, catch a merge whose only
    shared evidence is generic legal/judicial-PROCEDURE vocabulary (see
    _PROCEDURAL_OVERLAP_KW above) - Phase 29C found #16667's real A->B merge
    passed _recurring_entity_only_veto() cleanly (none of "against", "conduct",
    "law", "students", "take" are political/geographic entities) while still
    being exactly the same class of failure: same broad topic, moderate
    similarity, zero incident-specific word in common.

    This is a SEPARATE, independent check - deliberately not folded into
    _recurring_entity_only_veto() itself, so that function and its own Phase
    28B regression evidence keep applying completely unmodified. Same
    mechanism, same HIGH_SIM escape valve as every other veto in this module,
    same "reject only when NO specific word survives" contract. A merge that
    shares even one real, non-generic, non-recurring-entity, non-procedural
    word (a name, a case, a specific place beyond the recurring ones, a
    specific claim) keeps its incident-specific evidence and is never touched
    by this function - see the module-level regression tests
    (test_phase30a_incident_identity.py) for the full evidence, including a
    broad, non-curated sample of 20 real multi-day event splits with zero
    false negatives.

    Deliberately does NOT touch: MIN_SHARED, STRONG_SIM, JOIN_THRESHOLD,
    HIGH_SIM, XMERGE_SIM, XMERGE_MIN_SHARED, within-batch clustering (Phase
    26C's _gating_keywords()/_GENERIC_KW), Story Memory/relationship-judge
    matching, or Storyline creation. A merge rejected here simply becomes its
    own new event, exactly like every other veto in this module - it is NOT
    routed into an automatically-created Storyline."""
    if sim >= cluster.HIGH_SIM:
        return False                      # extreme-similarity exception (same pattern/threshold as every other veto here)
    specific = shared_merge_keywords - _RECURRING_ENTITY_KW - _PROCEDURAL_OVERLAP_KW
    return not specific


def _recurring_entity_only_veto(shared_merge_keywords, sim):
    """Paksh 28/28B: cross-cycle-merge incident-identity veto.

    _topic_mismatch_veto() (Paksh 10, above) catches a new cluster bleeding
    into an event of a DIFFERENT broad topic. It does not, and was never
    designed to, catch two clusters that share the same broad topic AND the
    same recurring political/geographic actor but are otherwise about
    different specific incidents (confirmed: #17289) - _guess_topic() on the
    new cluster's text agrees with the event's own topic in exactly that case,
    so the topic veto does not fire.

    This veto closes that specific gap, narrowly: a cross-cycle merge whose
    ONLY shared merge_keywords() are drawn from _RECURRING_ENTITY_KW (i.e. no
    incident-specific word survives) is rejected UNLESS similarity is at or
    above the already-established HIGH_SIM threshold - the same "extreme-
    similarity exception" _topic_mismatch_veto() already uses, not a new
    number. Ordinary, keyword-confirmed continuing coverage is unaffected: any
    merge that shares even one real, non-recurring-entity word (team name,
    person, specific claim, specific place beyond the recurring one, etc.)
    keeps its incident-specific evidence and is never touched by this
    function. Verified against real cached embeddings for #17289 (rejected,
    as intended) and #8672/#8907/#8555/#8808/#16558/#8016 (all preserved -
    each shares a genuine incident-specific word, e.g. "fast"/"cjp" for #8672,
    "parliament"/"jantar"/"mantar" for #8555, "sensex"/"nifty" for #16558,
    "सोनम"/"वांगचुक" for the Hindi control #8016) - see the Phase 28B shadow
    replay and its accompanying regression test for the full evidence.

    Deliberately does NOT touch: MIN_SHARED, STRONG_SIM, JOIN_THRESHOLD,
    HIGH_SIM, XMERGE_SIM, XMERGE_MIN_SHARED, within-batch clustering, Story
    Memory/relationship-judge matching, or Storyline creation. A merge
    rejected here simply becomes its own new event, exactly like a
    _topic_mismatch_veto() rejection - it is NOT routed into an automatically-
    created Storyline; whether it is later judged a genuine related-story
    relationship remains entirely the existing relationship judge's call."""
    if sim >= cluster.HIGH_SIM:
        return False                      # extreme-similarity exception (same pattern/threshold as the topic veto)
    specific = shared_merge_keywords - _RECURRING_ENTITY_KW
    return not specific


# Phase 28B: narrow material-change signal for cross-cycle merges (see
# recount_event()'s MERGE_RESUMMARISE docstring - a merge accepted on
# similarity alone, with no confirming incident-specific keyword, is exactly
# the case where the pre-merge narrative is most likely to no longer describe
# the post-merge article set, since there was never lexical confirmation that
# the two clusters are about the same specifics). Deliberately not a multi-
# factor score: article-count/date-span/topic-divergence signals were
# considered (Phase 28B design) but a merge that ALREADY required the
# HIGH_SIM-alone escape valve (no shared incident-specific word at all) is a
# strictly narrower, more directly evidenced trigger than any size-based
# heuristic - a real high-volume routine continuation (e.g. #8555's day-2
# spike, 21->192 articles) still shares genuine incident-specific keywords and
# would NOT trigger this, while a similarity-only admission never has that
# lexical confirmation by definition. This DOES fire for any future merge that
# takes the same HIGH_SIM path #17289 would have needed had it not been
# rejected outright by _recurring_entity_only_veto() above.
def _merge_needs_resummarise(shared_merge_keywords, sim):
    if sim >= cluster.HIGH_SIM:
        specific = shared_merge_keywords - _RECURRING_ENTITY_KW
        return not specific
    return False


def _merge_into_existing(details, articles):
    """Fold each new cluster that continues a RECENT event into that event (assign its
    articles + recount), and return the id-lists of the UNMATCHED clusters (>=2 outlets)
    so they go on to become new events through the normal path.

    Paksh 10: `articles` (the full unclustered-articles list `details` was built
    from) is now required, so a cluster's own combined text is reconstructable for
    the topic-consistency veto below - `details` entries only ever carried a single
    `sample_title`, not enough text for a meaningful topic guess."""
    if not details:
        return []
    events = get_recent_events_for_merge(days=cluster.MERGE_WINDOW_DAYS)
    ev_clusters = []
    for e in events:
        arts = e["articles"]
        centroid = cluster.cluster_centroid([cluster._text_of(x) for x in arts])
        if centroid is None:
            continue
        kw = cluster.merge_keywords(arts)
        if len(kw) > cluster.XMERGE_MAX_EVENT_KW or e.get("source_count", 0) > 60:
            continue                                  # grab-bag / over-merged: never a merge target
        langs = [x["language"] for x in arts]
        ev_clusters.append({**e, "centroid": centroid, "keywords": kw,
                            "lang": max(set(langs), key=langs.count) if langs else "en"})
    raw_matches = cluster.match_clusters_to_events(details, ev_clusters) if ev_clusters else []
    articles_by_id = {a["id"]: a for a in articles}
    matches, vetoed, vetoed_entity, vetoed_procedural = [], 0, 0, 0
    for m in raw_matches:
        if _topic_mismatch_veto(m["cluster"], m["event"], articles_by_id, m["sim"]):
            vetoed += 1
            continue
        if _recurring_entity_only_veto(m["shared"], m["sim"]):
            vetoed_entity += 1
            continue
        if _generic_procedural_only_veto(m["shared"], m["sim"]):
            vetoed_procedural += 1
            continue
        matches.append(m)
    matched = {id(m["cluster"]) for m in matches}
    for m in matches:
        assign_articles_to_event(m["cluster"]["ids"], m["event"]["event_id"])
        # Phase 30A: _merge_needs_resummarise() deliberately left unextended (only
        # subtracts _RECURRING_ENTITY_KW, not _PROCEDURAL_OVERLAP_KW) - it only ever
        # fires on the sim>=HIGH_SIM branch, which _generic_procedural_only_veto()
        # (like every veto in this module) never touches; the two conditions are
        # disjoint by construction (sim<HIGH_SIM vs sim>=HIGH_SIM), so there is no
        # accepted merge this phase changes the resummarise decision for.
        resummarise = MERGE_RESUMMARISE or _merge_needs_resummarise(m["shared"], m["sim"])
        recount_event(m["event"]["event_id"], resummarise=resummarise)
    timings.count("editorial.stories_merged", lambda: len(matches))
    if matches:
        print(f"Cross-cycle merge: folded {len(matches)} continuing cluster(s) "
              f"into existing events (no duplicates created).")
    if vetoed:
        print(f"Cross-cycle merge: vetoed {vetoed} candidate merge(s) on a confident "
              f"topic mismatch (became new event(s) instead).")
    if vetoed_entity:
        print(f"Cross-cycle merge: vetoed {vetoed_entity} candidate merge(s) - only "
              f"recurring-entity keywords shared, no incident-specific evidence "
              f"(became new event(s) instead).")
    if vetoed_procedural:
        print(f"Cross-cycle merge: vetoed {vetoed_procedural} candidate merge(s) - only "
              f"generic legal/procedural keywords shared, no incident-specific evidence "
              f"(became new event(s) instead).")
    return [d["ids"] for d in details
            if id(d) not in matched and d["source_count"] >= MIN_SOURCES_PER_EVENT]


def _event_created_at(rows, oldest=False):
    """The newest (or, with oldest=True, the earliest) member-article publish date, as a
    naive-UTC ISO string. Parses ISO-8601 (RSS) and YYYYMMDD (GDELT); clamps to now so a
    backdated event can never sort ahead of live ones; returns None if nothing parses
    (caller then falls back to now). Never raises.

    oldest=True is Phase 24B/F4's addition, used by story_memory.py to date a Context
    block's historical event by when its coverage actually began (grounded in immutable
    per-article publish timestamps) rather than by events.created_at (when Paksh's own
    pipeline happened to create/re-create that DB row, which can legitimately postdate an
    earlier real-world story - confirmed the cause of a reader-visible backwards date on
    event 17464's Context block). The default (newest, oldest=False) is unchanged for
    every existing caller."""
    best = None
    now = datetime.now(timezone.utc)
    for r in rows:
        raw = (r.get("published") or "").strip()
        if not raw:
            continue
        dt = None
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            if re.fullmatch(r"\d{8}", raw):                # GDELT seendate: YYYYMMDD
                try:
                    dt = datetime(int(raw[:4]), int(raw[4:6]), int(raw[6:8]), tzinfo=timezone.utc)
                except ValueError:
                    dt = None
        if dt is None:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if dt > now:                                       # bad/future feed date
            dt = now
        if best is None or (dt < best if oldest else dt > best):
            best = dt
    if best is None:
        return None
    return best.astimezone(timezone.utc).replace(tzinfo=None).isoformat()


def main():
    if LLM_BACKEND == "ollama":
        print("\n=== Paksh analysis (LOCAL via Ollama: %s) ===" % MODEL)
    elif LLM_BACKEND == "pool":
        try:
            from ai_providers import active_providers
            names = ", ".join(p["name"] for p in active_providers()) or "NONE - add a key to ai_keys.env"
        except Exception as e:
            names = f"(pool error: {e})"
        print("\n=== Paksh analysis (provider POOL: %s) ===" % names)
    else:
        print("\n=== Paksh analysis (Gemini: %s) ===" % MODEL)
    reset_retry_stats()   # Paksh 7B (F2): fresh counters for this run, not a prior one
    init_db()
    from ingest import is_junk
    timings.mark("db_read")
    articles = get_unclustered_articles()
    before = len(articles)
    timings.count("cluster.reports_in_window", before)
    articles = [a for a in articles if not is_junk(a.get("title", ""))]
    dropped = before - len(articles)
    print(f"Found {len(articles)} un-grouped articles."
          + (f" (skipped {dropped} horoscope/recipe/tag pages)" if dropped else ""))
    if len(articles) < 2:
        print("Not enough articles yet. Run `python ingest.py` first.\n")
        return

    timings.mark("cluster_and_merge")
    print("Clustering (embeddings) ...")
    if MERGE_ENABLED:
        try:
            details = cluster.cluster_with_details(articles)
        except Exception as e:
            print(f"    embedding clustering unavailable ({e}); using LLM fallback")
            details = None
        clusters = (_merge_into_existing(details, articles) if details is not None
                    else _cluster_articles_llm(articles))
    else:
        clusters = cluster_articles(articles)

    # Quality gate: an event needs >=2 RATED outlets so its bias bar is a real
    # comparison. Unrated outlets (the GDELT long tail, syndication farms like
    # iHeart subdomains or the World News Network) add breadth but cannot create
    # an event on their own -> this drops all-unrated / content-farm junk clusters
    # and stops them from eating the per-run summary budget.
    timings.mark("choose_stories")
    src_by_id = {a["id"]: a["source"] for a in articles}

    def _rated_count(ids):
        return len({src_by_id.get(i) for i in ids
                    if lean_of(src_by_id.get(i, "")) != "unrated"})

    # Bias-bar breadth = DISTINCT VOTING outlets (India-spectrum left/centre/right).
    # International-tier outlets (foreign wires + the verified foreign registry) count
    # as "rated" for the qualification gate, but they do NOT vote - so an all-foreign
    # world cluster can still become an event (it lands in the World/international
    # section), it just must never out-rank a real India story for the scarce LLM
    # summary budget. Ranking by voting breadth first keeps India-first priority.
    def _voting_count(ids):
        return len({src_by_id.get(i) for i in ids
                    if lean_of(src_by_id.get(i, "")) in LEAN_ORDER})

    qualified = [ids for ids in clusters if _rated_count(ids) >= MIN_RATED_PER_EVENT]
    # rank by VOTING (bias-bar) breadth first, then any rated breadth, then total
    # breadth - so well-rated India stories win the budget over foreign-world or
    # syndication-inflated ones
    qualified.sort(key=lambda ids: (_voting_count(ids), _rated_count(ids), len(ids)),
                   reverse=True)
    print(f"Found {len(clusters)} multi-outlet cluster(s); "
          f"{len(qualified)} have >={MIN_RATED_PER_EVENT} rated outlets.")
    if not qualified:
        print("No events with enough rated coverage yet. Ingest more and retry.\n")
        return

    budget = qualified[:MAX_EVENTS_PER_RUN]
    n_llm = min(LLM_EVENT_BUDGET, len(budget))
    print(f"Publishing {len(budget)} event(s): top {n_llm} via {LLM_BACKEND} "
          f"summary, {len(budget) - n_llm} extractive (no model call).\n")

    timings.mark("db_read")
    rows_by_rank = [get_articles_by_ids(ids) for ids in budget]
    timings.mark("write_texts")
    # the slow part: summarise the top n_llm events
    if LLM_BACKEND == "hybrid":
        nloc = min(LLM_LOCAL_BUDGET, n_llm)
        print(f"  Summarising {nloc} locally (Ollama: {OLLAMA_MODEL}) + "
              f"{n_llm - nloc} via Gemini ({GEMINI_MODEL}, {LLM_CONCURRENCY} workers) ...")
        llm_analyses = (_run_summaries(rows_by_rank[:nloc], 1, backend="ollama")
                        + _run_summaries(rows_by_rank[nloc:n_llm], LLM_CONCURRENCY, backend="gemini"))
    elif LLM_BACKEND == "unified":
        # Phase 30C-N: single rolling dispatch across ALL n_llm events (not two
        # pre-split sequential batches like hybrid above) - each of the
        # LLM_CONCURRENCY=8 workers decides per-event, via _dispatch_unified(),
        # whether Ollama's bounded lane (max LLM_LOCAL_BUDGET assignments,
        # concurrency 1) or the capacity-aware pool handles it. Global
        # concurrency never exceeds LLM_CONCURRENCY - Ollama's own slot is a
        # nested sub-limit, not an addition to it.
        print(f"  Summarising {n_llm} via unified dispatch (Ollama fixed lane: "
              f"max {LLM_LOCAL_BUDGET} @ concurrency {OLLAMA_MAX_CONCURRENT}, "
              f"then capacity-aware pool) with {LLM_CONCURRENCY} workers ...")
        llm_analyses = _run_summaries(rows_by_rank[:n_llm], LLM_CONCURRENCY, dispatch_fn=_dispatch_unified)
    elif LLM_BACKEND == "rounds":
        # Phase 30C-P: bounded multi-round work queue - up to MAX_ROUNDS=3 sequential,
        # hard-barriered passes. Unlike "unified" above, there is NEVER a same-round
        # provider fallback: a failed attempt returns the work item to the NEXT
        # round's queue, where a DIFFERENT provider is chosen. See
        # _run_generation_rounds()/_dispatch_one() above for the full mechanism.
        print(f"  Summarising {n_llm} via bounded multi-round dispatch (max "
              f"{MAX_ROUNDS} rounds, one provider per round, no same-round "
              f"fallback; Ollama fixed lane: max {LLM_LOCAL_BUDGET} @ concurrency "
              f"{OLLAMA_MAX_CONCURRENT}, then capacity-aware pool) with "
              f"{LLM_CONCURRENCY} workers ...")
        work_items = [_WorkItem(i, rows_by_rank[i]) for i in range(n_llm)]
        telemetry = _RoundTelemetry()
        exhausted = set(_run_generation_rounds(work_items, telemetry=telemetry))
        llm_analyses = [postprocess(_extractive_raw(it.rows), it.rows) if it in exhausted
                         else it.result for it in work_items]
        telemetry.finalize(len(work_items) - len(exhausted), len(exhausted))
        for line in telemetry.summary_lines():
            print(" ", line)
    else:
        if n_llm and LLM_CONCURRENCY > 1:
            print(f"  Summarising top {n_llm} with {LLM_CONCURRENCY} concurrent workers ...")
        llm_analyses = _run_summaries(rows_by_rank[:n_llm], LLM_CONCURRENCY)

    timings.mark("db_write")
    timings.counts("editorial.", {"stories_processed": n_llm, "stories_created": lambda: len(budget)})
    llm_n = ext_n = 0
    for rank, ids in enumerate(budget):
        rows = rows_by_rank[rank]
        if rank < n_llm:
            analysis = llm_analyses[rank]                 # precomputed (maybe in parallel)
        else:
            analysis = postprocess(_extractive_raw(rows), rows)   # instant, no model call

        created = _event_created_at(rows) if BACKDATE else None
        event_id = insert_event(analysis, is_demo=False, created_at=created)  # serial + ordered
        assign_articles_to_event(ids, event_id)
        if analysis.get("summary_method") == "extractive":
            ext_n += 1
        else:
            llm_n += 1
        if rank < n_llm:
            c = analysis["coverage"]
            print(f"  [{rank + 1}/{n_llm}] [{analysis['topic']}] {analysis['title'][:54]}  "
                  f"(L:{c['left']['count']} C:{c['center']['count']} R:{c['right']['count']})")
            # Phase 30C-P3: multi-round recovery trace - observability only, gated to
            # "rounds" and only for items that actually needed redistribution (>1
            # attempt) or were exhausted, so a normal run's log stays quiet. event_id
            # is only known HERE (after insert_event()), not inside _dispatch_one().
            if LLM_BACKEND == "rounds" and (len(work_items[rank].attempts) > 1
                                             or work_items[rank] in exhausted):
                trace = " -> ".join(f"R{a['round']}:{a['provider']}:{a['result']}"
                                     for a in work_items[rank].attempts)
                print(f"      event #{event_id}: {trace} -> final={analysis.get('summary_method')}")

    print("-" * 40)
    print(f"Published {llm_n + ext_n} event(s): {llm_n} LLM brief(s), "
          f"{ext_n} extractive.")
    # Paksh 7B (F2): retry-observability summary - see _RETRY_STATS above.
    stats = get_retry_stats()
    timings.counts("editorial.", stats)
    llm_calls = stats["first_pass_complete"] + stats["retry_attempted"]
    if llm_calls:
        print(f"Retry: {stats['first_pass_complete']}/{llm_calls} first-pass complete, "
              f"{stats['retry_attempted']} retried "
              f"({stats['retry_rescued']} rescued, {stats['retry_not_rescued']} not rescued, "
              f"{stats['retry_failed']} failed).")
    print("\nNext:  python export_static.py\n")


if __name__ == "__main__":
    with timings.program("analyze"):
        main()