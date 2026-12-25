"""Piper voice manager: discover voices, parse MODEL_CARD, enforce license.

Piper's engine is GPL-3.0, but every voice carries its OWN license in its
MODEL_CARD — some (e.g. lessac-derived) exclude commercial synthesis.
Until now `senses_speak` trusted the caller to claim license_checked=true.
Now the card itself is read and classified, and commercial synthesis with
a non-commercial or unknown-license voice is refused before Piper loads.
Unknown is never guessed permissive.
"""
import json, os, re
from dataclasses import dataclass, asdict

class LicenseError(PermissionError): pass

_NONCOMMERCIAL = [
    r"cc[-\s]?by[-\s]?nc", r"non[-\s]?commercial",
    r"commercial[^.\n]{0,60}\b(not|no|prohibit\w*|exclud\w*|forbid\w*|disallow\w*)\b",
    r"\b(not|no|never)\b[^.\n]{0,40}commercial",
    r"personal use only", r"research use only",
]
_PERMISSIVE = [
    (r"\bcc0\b|public domain", "CC0 / public domain"),
    (r"cc[-\s]?by(?![-\s]?nc)", "CC-BY"),
    (r"\bmit license\b|\bmit\b", "MIT"),
    (r"apache[-\s]?2", "Apache-2.0"),
]

@dataclass
class Voice:
    name: str
    path: str
    config_path: str | None = None
    card_path: str | None = None
    language: str | None = None
    sample_rate: int | None = None
    speakers: int | None = None
    license_name: str = "unknown"
    commercial: bool | None = None   # True allowed, False excluded, None unknown
    evidence: str | None = None      # the MODEL_CARD line that decided it
    def to_dict(self): return asdict(self)

def classify_license(card_text):
    """-> (license_name, commercial True/False/None, evidence line)."""
    for line in card_text.splitlines():
        low = line.lower()
        for pat in _NONCOMMERCIAL:
            if re.search(pat, low):
                return ("non-commercial", False, line.strip()[:160])
    for line in card_text.splitlines():
        low = line.lower()
        for pat, name in _PERMISSIVE:
            if re.search(pat, low):
                return (name, True, line.strip()[:160])
    return ("unknown", None, None)

def _card_for(onnx_path):
    d, stem = os.path.dirname(onnx_path), os.path.basename(onnx_path)[:-5]
    for cand in (os.path.join(d, stem + ".MODEL_CARD"),
                 os.path.join(d, "MODEL_CARD"),
                 os.path.join(d, "MODEL_CARD.md")):
        if os.path.isfile(cand): return cand
    return None

def inspect_voice(onnx_path):
    """Read one Piper voice (.onnx + .onnx.json config + MODEL_CARD)."""
    if not os.path.isfile(onnx_path):
        raise FileNotFoundError(f"voice not found: {onnx_path}")
    v = Voice(name=os.path.basename(onnx_path)[:-5], path=onnx_path)
    cfg = onnx_path + ".json"
    if os.path.isfile(cfg):
        v.config_path = cfg
        try:
            with open(cfg) as fh: data = json.load(fh)
            v.sample_rate = (data.get("audio") or {}).get("sample_rate")
            v.speakers = data.get("num_speakers")
            lang = data.get("language") or {}
            v.language = lang.get("code") or data.get("dataset")
        except (ValueError, OSError):
            pass  # unreadable config: voice still listed, fields stay None
    v.card_path = _card_for(onnx_path)
    if v.card_path:
        try:
            with open(v.card_path, errors="replace") as fh: text = fh.read()
            v.license_name, v.commercial, v.evidence = classify_license(text)
        except OSError:
            pass
    return v

def discover_voices(dirs):
    """Every Piper voice under dirs (recursive), sorted by name."""
    found = []
    for root in dirs:
        for dirpath, _sub, files in os.walk(root):
            for f in sorted(files):
                if f.endswith(".onnx"):
                    found.append(inspect_voice(os.path.join(dirpath, f)))
    return sorted(found, key=lambda v: v.name)

def check_voice(onnx_path, commercial=False):
    """Verdict dict; raises LicenseError when use is not allowed.

    Commercial synthesis requires a card that affirmatively allows it:
    non-commercial and unknown-license voices are both refused.
    Non-commercial use is allowed but the verdict still reports the
    license honestly (unknown stays unknown, never upgraded)."""
    v = inspect_voice(onnx_path)
    if commercial and v.commercial is not True:
        why = ("its MODEL_CARD excludes commercial synthesis"
               if v.commercial is False else
               "no MODEL_CARD affirmatively allows commercial synthesis")
        raise LicenseError(
            f"refusing commercial synthesis with voice {v.name!r}: {why} "
            f"(license={v.license_name}"
            + (f", evidence: {v.evidence!r}" if v.evidence else "") + ")")
    return {"voice": v.to_dict(), "commercial_use": commercial,
            "allowed": True,
            "warning": None if v.commercial is not None else
            "license unknown — read the MODEL_CARD before relying on this voice"}
