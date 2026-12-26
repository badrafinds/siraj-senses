"""Conflict claims: corroboration's mirror image.

Corroboration (fusion.py) scores independent senses *agreeing*.
This module flags independent senses *disagreeing* — the failure mode
the fusion literature calls modality conflict / sabotage: one
high-confidence sense quietly overriding the others (Discounted Belief
Fusion, AISTATS 2025; "When One Modality Sabotages the Others",
NeurIPS 2025 workshop).

Design rule taken from that literature: **conflict requires
confidence.** An uncertain sense cannot create a serious conflict,
because the agent should simply trust the confident one. So severity
is discounted by the *weaker* side:

    severity = min(confidence_a, confidence_b) * contradiction

where ``contradiction`` in 0..1 says how directly the two events
cannot both be right (1.0 = same slot, different value). Severity is
a transparent routing heuristic — "verify this before acting" — not
a calibrated probability, same honesty rule as corroboration.

Deterministic detectors only; nothing here guesses:
- speech_without_voice: a transcript segment no voice-activity
  window overlaps, while VAD did run (possible hallucinated ASR).
- voice_without_speech: a voice window no transcript overlaps
  (words possibly missed).
- seen_vs_heard_mismatch: OCR and speech texts that are clearly the
  same utterance (token overlap) but not identical — one misread.
- same_slot_text: two OCR texts on the same box (IoU >= 0.7) with
  different wording.
- same_slot_label: two vision labels on the same box (IoU >= 0.7)
  disagreeing on what the object is.
- numeric_slot_mismatch: two senses read different numbers for the
  same labelled slot (OCR "Total 4,900" vs document "Total 490").
  Number parsing never guesses a separator: "1,234" keeps both
  candidate readings {1234, 1.234} and senses conflict only when
  their candidate sets are disjoint. Identifiers (leading-zero or
  long digit strings, invoice/phone slots) and dates are not
  arithmetic and are skipped. Each conflict names a likely cause
  (decimal shift, sign flip, digit transposition, glyph-confusion
  suspect) -- a hint for verification, never a silent correction.
"""
import math
import re
from .events import SenseEvent, Modality


def _iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    union = area(a) + area(b) - inter
    return inter / union if union else 0.0


def _norm_text(s):
    return " ".join(str(s).lower().split()).strip(" .")


def _tokens(s):
    return set(_norm_text(s).split())


def _overlaps(a, b):
    return (a.start is not None and b.start is not None
            and a.start < (b.end or b.start)
            and b.start < (a.end or a.start))


def conflict_severity(conf_a, conf_b, contradiction=1.0):
    """Weaker side caps severity: conflict requires confidence."""
    return round(min(conf_a, conf_b)
                 * max(0.0, min(1.0, contradiction)), 4)


def _conflict(kind, text, events, severity, extra=None):
    out = {"kind": kind, "claim": text, "severity": severity,
           "modalities": sorted({e.modality.value for e in events}),
           "events": [e.id for e in events],
           "action": "verify_before_acting"}
    if extra:
        out.update(extra)
    return out


# --- numeric slots -------------------------------------------------
# Document-AI failure research in one line: a misread digit produces
# fluent, plausible JSON; deterministic arithmetic checks catch what
# confidence scores cannot. Separators are the trap -- 1,234.56 and
# 1.234,56 are the same number, 1,234 alone is genuinely ambiguous --
# so parsing returns candidate values and disagreement must survive
# every candidate reading before it is called a conflict.

_NUMBER_RE = re.compile(
    r"(?<![\w.,/:-])\(?-?"
    r"(?:\d{1,3}(?:[ .,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d+)?)"
    r"%?\)?(?![\w/]|\.\d|-\d|:\d)")

_SLOT_KEYWORDS = {
    "total", "subtotal", "tax", "vat", "price", "cost", "amount",
    "due", "balance", "quantity", "qty", "discount", "fee", "rate",
    "weight", "height", "length", "width", "age", "count", "score",
    "temperature", "distance", "duration", "rent", "salary",
    "payment", "deposit", "change", "tip", "shipping"}
_SLOT_SYNONYMS = {"qty": "quantity"}
_IDENTIFIER_SLOTS = {"invoice", "order", "phone", "id", "number",
                     "ref", "reference", "account", "zip", "code",
                     "year", "date"}
_STOPWORDS = {"the", "a", "an", "is", "are", "was", "of", "for",
              "to", "in", "on", "at", "by", "with", "and", "or",
              "it", "this", "that", "be", "equals"}
_UNITS = {"$": "usd", "usd": "usd", "dollar": "usd", "dollars": "usd",
          "\u20ac": "eur", "eur": "eur", "euro": "eur", "euros": "eur",
          "\u00a3": "gbp", "gbp": "gbp", "dzd": "dzd",
          "dinar": "dzd", "dinars": "dzd", "%": "%", "percent": "%",
          "kg": "kg", "g": "g", "km": "km", "m": "m", "cm": "cm",
          "mm": "mm", "days": "days", "day": "days",
          "hours": "hours", "hour": "hours"}
_GLYPH_PAIRS = {frozenset(p) for p in
                ("17", "86", "83", "56", "08", "27", "49", "38", "69")}


def number_candidates(raw):
    """Candidate values for a raw number token, never a guess.

    Both separators present: the last is decimal (1,234.56 and
    1.234,56 both -> 1234.56). One separator with exactly three
    digits after it is ambiguous (1,234 -> {1234, 1.234}).
    Parentheses mean negative, accounting style. Returns a sorted
    tuple, empty when the token is not a usable number."""
    s = str(raw).strip().rstrip("%")
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace(" ", "")
    if s.startswith("-"):
        negative, s = True, s[1:]
    if not s or not any(c.isdigit() for c in s):
        return ()
    values = []
    if "." in s and "," in s:
        decimal = "." if s.rfind(".") > s.rfind(",") else ","
        other = "," if decimal == "." else "."
        values = [float(s.replace(other, "").replace(decimal, "."))]
    elif "." in s or "," in s:
        sep = "." if "." in s else ","
        parts = s.split(sep)
        if len(parts) > 2:
            if all(len(p) == 3 for p in parts[1:]):
                values = [float("".join(parts))]
        elif len(parts[1]) == 3 and len(parts[0]) <= 3:
            values = [float("".join(parts)),
                      float(parts[0] + "." + parts[1])]
        else:
            values = [float(parts[0] + "." + parts[1])]
    else:
        values = [float(s)]
    if negative:
        values = [-v for v in values]
    return tuple(sorted(set(values)))


def _slot_for(prefix, meta_slot=None):
    if meta_slot:
        return str(meta_slot).lower()
    words = re.findall(r"[A-Za-z\u00c0-\u00ff]+", prefix.lower())[-4:]
    for word in reversed(words):
        if word in _SLOT_KEYWORDS or word in _IDENTIFIER_SLOTS:
            return _SLOT_SYNONYMS.get(word, word)
    for word in reversed(words):
        if word not in _STOPWORDS:
            return word
    return None


def extract_numeric_slots(text, meta_slot=None):
    """Labelled numbers in a text: [{slot, raw, candidates, unit}].

    A number needs a label (nearest keyword before it, or
    ``meta_slot``) to be comparable across senses; bare numbers,
    identifiers and dates are skipped, never guessed at."""
    text = str(text or "")
    out = []
    for match in _NUMBER_RE.finditer(text):
        raw = match.group(0)
        digits = re.sub(r"\D", "", raw)
        plain = re.fullmatch(r"\(?-?\d+%?\)?", raw)
        if plain and (len(digits) >= 7
                      or (len(digits) > 1 and digits.startswith("0"))):
            continue  # identifier, not arithmetic
        slot = _slot_for(text[:match.start()], meta_slot)
        if not slot or slot in _IDENTIFIER_SLOTS:
            continue
        candidates = number_candidates(raw)
        if not candidates:
            continue
        unit = None
        tail = text[match.end():match.end() + 12].strip().lower()
        head = text[max(0, match.start() - 2):match.start()]
        if raw.endswith("%"):
            unit = "%"
        elif tail:
            unit = _UNITS.get(re.split(r"[^a-z\u20ac\u00a3$%]+",
                                       tail)[0])
        if unit is None:
            unit = _UNITS.get(head.strip()[-1:].lower())
        out.append({"slot": slot, "raw": raw,
                    "candidates": list(candidates), "unit": unit})
    return out


def _numbers_agree(a, b):
    return any(abs(x - y) <= 0.01
               or abs(x - y) <= 0.001 * max(abs(x), abs(y))
               for x in a for y in b)


def _likely_cause(a, b):
    va, vb = a["candidates"], b["candidates"]
    if any(x == -y and x != 0 for x in va for y in vb):
        return "sign_flip_suspect"
    for x in va:
        for y in vb:
            if x and y and (x / y > 0):
                ratio = max(abs(x), abs(y)) / min(abs(x), abs(y))
                if ratio >= 9 and abs(math.log10(ratio)
                                      - round(math.log10(ratio))) < 0.02:
                    return "decimal_shift_suspect"
    da = re.sub(r"\D", "", a["raw"]).lstrip("0")
    db = re.sub(r"\D", "", b["raw"]).lstrip("0")
    if da and sorted(da) == sorted(db) and da != db:
        return "digit_transposition_suspect"
    if len(da) == len(db) and da != db:
        diffs = [(x, y) for x, y in zip(da, db) if x != y]
        if len(diffs) == 1 and frozenset(diffs[0]) in _GLYPH_PAIRS:
            return "glyph_confusion_suspect"
    return "value_mismatch"


def _numeric_conflicts(events):
    pool = [e for e in events if e.text and e.modality in
            (Modality.OCR, Modality.TEXT, Modality.SPEECH)]
    slots = [(e, s) for e in pool for s in extract_numeric_slots(
        e.text, (e.meta or {}).get("slot"))]
    out, seen = [], set()
    for i, (ea, sa) in enumerate(slots):
        for eb, sb in slots[i + 1:]:
            if ea.id == eb.id or sa["slot"] != sb["slot"]:
                continue
            if sa["unit"] and sb["unit"] and sa["unit"] != sb["unit"]:
                continue  # 50 kg vs 50 g is conversion, not conflict
            if _numbers_agree(sa["candidates"], sb["candidates"]):
                continue
            key = (sa["slot"], tuple(sorted((ea.id, eb.id))),
                   tuple(sorted((sa["raw"], sb["raw"]))))
            if key in seen:
                continue
            seen.add(key)
            cause = _likely_cause(sa, sb)
            va, vb = min(((x, y) for x in sa["candidates"]
                          for y in sb["candidates"]),
                         key=lambda p: (max(abs(p[0]), abs(p[1]))
                                        / min(abs(p[0]), abs(p[1]))
                                        if p[0] and p[1] else 1e9))
            if cause == "sign_flip_suspect" or not va or not vb:
                contradiction = 1.0 if cause == "sign_flip_suspect" else 0.9
            else:
                ratio = max(abs(va), abs(vb)) / min(abs(va), abs(vb))
                contradiction = 0.6 + 0.4 * min(1.0, math.log10(ratio))
            out.append(_conflict(
                "numeric_slot_mismatch",
                f"{sa['slot']} reads {sa['raw']} "
                f"({ea.modality.value}) vs {sb['raw']} "
                f"({eb.modality.value}) -- {cause}",
                [ea, eb],
                conflict_severity(ea.confidence, eb.confidence,
                                  contradiction),
                {"slot": sa["slot"],
                 "values": [sa["raw"], sb["raw"]],
                 "candidates": [sa["candidates"], sb["candidates"]],
                 "likely_cause": cause}))
    return out


def find_conflicts(events: list[SenseEvent],
                   min_confidence: float = 0.25) -> list[dict]:
    """Ranked conflicts (worst first) among events at/above the
    confidence floor. Absence of a sense is never a conflict: VAD
    must have run for speech_without_voice to mean anything."""
    ev = [e for e in events if e.confidence >= min_confidence]
    speech = [e for e in ev if e.modality == Modality.SPEECH]
    vad = [e for e in ev if e.modality == Modality.VOICE_ACTIVITY]
    texts = [e for e in ev if e.modality == Modality.OCR and e.text]
    objects = [e for e in ev if e.modality == Modality.VISION]
    out = _numeric_conflicts(ev)
    numeric_pairs = {tuple(sorted(c["events"])) for c in out}

    if vad:
        vad_conf = max(v.confidence for v in vad)
        for s in speech:
            if s.start is not None and not any(_overlaps(s, v) for v in vad):
                out.append(_conflict(
                    "speech_without_voice",
                    f"speech {s.text!r} has no voice activity under it",
                    [s], conflict_severity(s.confidence, vad_conf)))
        for v in vad:
            if v.start is not None and speech and \
                    not any(_overlaps(v, s) for s in speech):
                out.append(_conflict(
                    "voice_without_speech",
                    "voice activity with no transcript over it",
                    [v], conflict_severity(
                        v.confidence,
                        max(s.confidence for s in speech), 0.6)))

    for t in texts:
        tt = _tokens(t.text)
        if len(tt) < 2:
            continue
        for s in speech:
            st = _tokens(s.text)
            if len(st) < 2 or _norm_text(t.text) == _norm_text(s.text):
                continue  # identical = corroboration, not conflict
            jaccard = len(tt & st) / len(tt | st)
            if tuple(sorted((t.id, s.id))) in numeric_pairs:
                continue  # numeric conflict already names the cause
            if jaccard >= 0.5:  # same utterance, different wording
                out.append(_conflict(
                    "seen_vs_heard_mismatch",
                    f"seen {t.text!r} vs heard {s.text!r}",
                    [t, s], conflict_severity(
                        t.confidence, s.confidence, 1.0 - jaccard)))

    for pool, kind, value in (
            (texts, "same_slot_text", lambda e: _norm_text(e.text)),
            (objects, "same_slot_label", lambda e: e.label.lower())):
        boxed = [e for e in pool if e.bbox
                 and all(0.0 <= v <= 1.0 for v in e.bbox)]
        for i, a in enumerate(boxed):
            for b in boxed[i + 1:]:
                iou = _iou(a.bbox, b.bbox)
                if iou >= 0.7 and value(a) != value(b):
                    out.append(_conflict(
                        kind,
                        f"{value(a)!r} vs {value(b)!r} on the same box",
                        [a, b], conflict_severity(
                            a.confidence, b.confidence, iou)))

    return sorted(out, key=lambda c: c["severity"], reverse=True)
