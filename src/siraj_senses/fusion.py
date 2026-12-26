"""The fusion brain: cross-modal grounding no single upstream provides.
Links OCR text to the detected object it sits on, speech segments to voice
activity, and produces one timeline an agent can reason over.

Corroboration: when *independent* senses agree on a claim (OCR text sits
on a detected object, heard/read text literally appears in a document,
speech falls inside a voice-activity window, OCR and speech produce the
same text), fusion scores how much stronger the claim is than any single
sense alone. The score is a discounted noisy-OR over modalities:

    score = 1 - prod(1 - confidence_m * link_weight_m)   per modality m

Only the strongest event per modality counts, so the same sense repeated
never inflates a claim — agreement must come from a different sense.
This is a transparent heuristic for ranking/routing, not a calibrated
probability: upstream confidences are not calibrated against each other.
"""
from .conflicts import find_conflicts
from .credibility import validate_discounts
from .routing import route_claims
from .events import SenseEvent, Modality


def _iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    union = area(a) + area(b) - inter
    return inter / union if union else 0.0


def _contains(outer, inner):
    return (outer[0] <= inner[0] and outer[1] <= inner[1]
            and outer[2] >= inner[2] and outer[3] >= inner[3])


def corroboration_score(support, credibility=None):
    """Discounted noisy-OR over independent modalities.

    ``support`` is a list of ``(event, link_weight)`` pairs, weight in
    0..1 expressing how tightly the event is linked to the claim
    (1.0 = exact/contained, lower = partial overlap). Returns
    ``(score, modalities)``; a single modality scores exactly its own
    discounted confidence — corroboration never invents strength.
    """
    discounts = validate_discounts(credibility)
    best = {}
    for event, weight in support:
        # Learned credibility (credibility.py) discounts a repeat
        # offender's effective confidence; it never boosts (<= 1).
        effective = (event.confidence * max(0.0, min(1.0, weight))
                     * discounts.get(event.source, 1.0))
        modality = event.modality.value
        if effective > best.get(modality, 0.0):
            best[modality] = effective
    remaining = 1.0
    for effective in best.values():
        remaining *= 1.0 - effective
    return round(1.0 - remaining, 4), sorted(best)


def _claim(kind, text, support, credibility=None):
    score, modalities = corroboration_score(support, credibility)
    return {"kind": kind, "claim": text, "score": score,
            "modalities": modalities,
            "events": [e.id for e, _ in support],
            "independent_senses": len(modalities)}


def fuse(events: list[SenseEvent], min_confidence: float = 0.25,
         stakes="normal", credibility=None) -> dict:
    """Fuse events; ``credibility`` optionally discounts sources by
    learned history ({source: discount in (0, 1]} or a
    credibility_from_sessions() report) so a repeat offender's
    claims score lower and routing verifies instead of accepting."""
    discounts = validate_discounts(credibility)
    ev = [e for e in events if e.confidence >= min_confidence]
    _norm = lambda e: e.bbox and all(0.0 <= v <= 1.0 for v in e.bbox)
    objects = [e for e in ev if e.modality == Modality.VISION and _norm(e)]
    texts = [e for e in ev if e.modality == Modality.OCR and e.bbox]
    groundable = [t for t in texts if _norm(t)]  # pixel boxes never ground wrong
    links, claims = [], []
    for t in groundable:
        best = None
        for o in objects:
            score = 1.0 if _contains(o.bbox, t.bbox) else _iou(o.bbox, t.bbox)
            if best is None or score > best[1]:
                best = (o, score)
        if best and best[1] > 0:
            links.append({"text_event": t.id, "text": t.text,
                          "on_object": best[0].label,
                          "object_event": best[0].id,
                          "score": round(best[1], 3)})
            claims.append(_claim(
                "text_on_object",
                f"{t.text!r} is printed on {best[0].label!r}",
                [(t, 1.0), (best[0], best[1])], discounts))
    speech = [e for e in ev if e.modality == Modality.SPEECH]
    vad = [e for e in ev if e.modality == Modality.VOICE_ACTIVITY]
    for s in speech:
        confirming = [v for v in vad
                      if v.start is not None and s.start is not None
                      and v.start <= s.start and (v.end or 0) >= (s.end or 0)]
        s.meta["vad_confirmed"] = bool(confirming) if vad else None
        if confirming:
            claims.append(_claim(
                "speech_is_voice",
                f"speech {s.text!r} is real voice activity",
                [(s, 1.0), (confirming[0], 1.0)], discounts))
    documents = [e for e in ev if e.modality == Modality.TEXT]
    # Cross-modal: OCR/speech text that literally appears in a read
    # document is grounded in that document (exact normalized match,
    # never fuzzy-invented).
    _norm_text = lambda s: " ".join(str(s).lower().split()).strip(" .")
    doc_links = []
    for e in texts + speech:
        needle = _norm_text(e.text)
        if len(needle) < 4:
            continue
        for d in documents:
            if needle in _norm_text(d.text):
                doc_links.append({"event": e.id, "modality": e.modality.value,
                                  "text": e.text, "document_event": d.id,
                                  "document": d.meta.get("path") or d.label})
                claims.append(_claim(
                    "text_in_document",
                    f"{e.text!r} appears in {d.meta.get('path') or d.label!r}",
                    [(e, 1.0), (d, 1.0)], discounts))
    # Two senses producing the same text independently (seen + heard).
    heard = {_norm_text(s.text): s for s in speech if len(_norm_text(s.text)) >= 4}
    for t in texts:
        match = heard.get(_norm_text(t.text))
        if match is not None:
            claims.append(_claim(
                "seen_and_heard",
                f"{t.text!r} was both seen and heard",
                [(t, 1.0), (match, 1.0)], discounts))
    # Merge duplicate claims (same kind + text): keep the strongest,
    # unioning support so extra independent senses still count once.
    merged = {}
    for c in claims:
        key = (c["kind"], c["claim"])
        if key not in merged or c["score"] > merged[key]["score"]:
            merged[key] = c
    corroboration = sorted(merged.values(),
                           key=lambda c: c["score"], reverse=True)
    conflicts = find_conflicts(ev, min_confidence)
    routing = route_claims(corroboration, conflicts, stakes)
    timeline = sorted(ev, key=lambda e: (e.start if e.start is not None else 0, e.ts))
    return {"events": [e.to_dict() for e in timeline],
            "grounding_links": links,
            "document_links": doc_links,
            "corroboration": corroboration,
            "conflicts": conflicts,
            "routing": routing,
            "credibility_applied": {src: d for src, d in
                                    sorted(discounts.items())
                                    if d < 1.0},
            "summary": {"objects": len(objects), "texts": len(texts),
                        "speech_segments": len(speech),
                        "documents": len(documents),
                        "corroborated_claims": len(corroboration),
                        "strongest_claim": (corroboration[0]["score"]
                                            if corroboration else None),
                        "conflicts": len(conflicts),
                        "worst_conflict": (conflicts[0]["severity"]
                                           if conflicts else None),
                        "accepted": sum(r["decision"] == "accept"
                                        for r in routing),
                        "verify": sum(r["decision"] == "verify"
                                      for r in routing),
                        "abstained": sum(r["decision"] == "abstain"
                                         for r in routing),
                        "transcript": " ".join(s.text for s in speech if s.text),
                        "read_text": " ".join(t.text for t in texts if t.text),
                        "document_text": "\n\n".join(d.text for d in documents if d.text)}}
