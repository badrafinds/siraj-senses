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
"""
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


def _conflict(kind, text, events, severity):
    return {"kind": kind, "claim": text, "severity": severity,
            "modalities": sorted({e.modality.value for e in events}),
            "events": [e.id for e in events],
            "action": "verify_before_acting"}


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
    out = []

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
