"""Degradation mirrors + gates: every sense honest without models.

look() already degraded honestly; now listen() and read_document()
match: stdlib facts always, each model runs when installed, a
named pip hint when not, nothing fabricated. Two gates on top:
digital silence never reaches Whisper (where it hallucinates),
and parse_ready=false (encrypted / zip-bomb shape) refuses before
the parser inflates anything. Plus crest-aware gain: loudness
gain capped by peak headroom, shortfall named, never fake LUFS.
Zero dependencies:  python3 examples/29_degradation_gates.py
"""
import math
import pathlib
import struct
import sys
import tempfile
import wave
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.pipeline import Senses

senses = Senses()

# quiet tone with one loud click: wide crest factor
samples = [int(1000 * math.sin(2 * math.pi * 440 * i / 16000))
           for i in range(16000)]
samples[8000] = 32000
wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
with wave.open(wav.name, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(16000)
    w.writeframes(b"".join(struct.pack("<h", s) for s in samples))
out = senses.listen(wav.name)
g = out["audio"]["gain_suggestion"]
print("listen senses_ran:", out["senses_ran"],
      "| missing:", [h["sense"] for h in out.get("missing_senses", [])])
print("crest-aware gain:", g["suggested_gain_db"], "dB, peak-limited:",
      g["peak_limited"], "| shortfall:", g["loudness_shortfall_db"],
      "dB ->", g["reason"])

# digital silence: gated before Whisper
sil = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
with wave.open(sil.name, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(16000)
    w.writeframes(b"\0\0" * 16000)
out = senses.listen(sil.name)
print("silence gates:", out["gates"])

# zip-bomb-shaped docx: refused before the parser
bomb = tempfile.NamedTemporaryFile(suffix=".docx", delete=False)
with zipfile.ZipFile(bomb.name, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", "<Types/>")
    z.writestr("word/document.xml", b"\0" * (60 * 1024 * 1024))
out = senses.read_document(bomb.name)
print("bomb docx refused:", out["refused"], "| issues:",
      out["refusal_issues"], "| markdown fabricated:",
      "markdown" in out)
