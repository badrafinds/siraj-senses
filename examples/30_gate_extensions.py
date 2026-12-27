"""Gate extensions: every sense honest, every route named.

speak() degrades like look()/listen()/read_document(): voice facts,
license verdict and a sayability audit always (Piper does no text
normalization -- "Dr." can end the sentence, "$49.99" is read
symbol-by-symbol; risky spans are named, never silently rewritten),
named pip hint when Piper is missing, never a fabricated WAV.
Streaming ears get pre-ASR gate parity: digital silence is never
handed to the transcriber. Documents get a two-signal scanned-PDF
verdict (font census + image census; one font is a scanner stamp,
blank is not a scan) and empty extraction on a scan names the OCR
route instead of returning silent empty markdown.
Zero dependencies:  python3 examples/30_gate_extensions.py
"""
import json
import os
import pathlib
import sys
import tempfile
import wave

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import document_facts, speech_text_facts
from siraj_senses.pipeline import Senses

senses = Senses()

# sayability audit: plain text clean, risky spans named
print("plain:", speech_text_facts(
    "The meeting moved to Tuesday morning.")["verdict"])
risky = speech_text_facts("Dr. Smith paid $49.99, up 12%.")
print("risky:", risky["verdict"], "| issues:", risky["issues"])

# speak without Piper: facts + hint, no fake WAV
d = tempfile.mkdtemp()
voice = os.path.join(d, "en_US-test-medium.onnx")
pathlib.Path(voice).write_bytes(b"fake-onnx")
pathlib.Path(voice + ".json").write_text(json.dumps(
    {"audio": {"sample_rate": 22050}, "num_speakers": 1}))
pathlib.Path(os.path.join(d, "en_US-test-medium.MODEL_CARD")
             ).write_text("License: CC-BY 4.0\n")
out_wav = os.path.join(d, "out.wav")
out = senses.speak("Hello from Siraj.", voice, out_wav)
print("speak senses_ran:", out["senses_ran"], "| wav_created:",
      out["wav_created"], "| missing:",
      [h["sense"] for h in out.get("missing_senses", [])])

# scanned PDF: image XObject, no fonts -> OCR route
pdf = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
pdf.write(b"%PDF-1.7\n1 0 obj << /Type /Page /Resources "
          b"<< /XObject << /Im0 2 0 R >> >> >> endobj\n"
          b"2 0 obj << /Type /XObject /Subtype /Image "
          b"/Width 2400 /Height 3300 >> endobj\n%%EOF\n")
pdf.close()
facts = document_facts(pdf.name)
print("scan census: fonts", facts["font_objects"], "images",
      facts["image_xobjects"], "->", facts["extraction_route"])

# silent stream: gated before the transcriber
sil = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
with wave.open(sil.name, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(16000)
    w.writeframes(b"\0\0" * 16000)
out = senses.listen_stream_file(sil.name, transcribe=True)
print("silent stream gates:", out["gates"],
      "| transcribed:", out["transcribed"])
