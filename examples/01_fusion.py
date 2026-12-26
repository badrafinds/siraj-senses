"""Example 1 — fusion brain, zero dependencies.

OCR text grounded on the object it sits on, speech confirmed against
voice activity, one timeline out. Run from the repo root:

    PYTHONPATH=src python3 examples/01_fusion.py
"""
from siraj_senses import Modality, SenseEvent, fuse

events = [
    SenseEvent(Modality.VISION, "invoice", 0.94,
               bbox=(0.1, 0.1, 0.9, 0.9), source="yolo"),
    SenseEvent(Modality.OCR, "text", 0.98, text="Total: 4,900 DZD",
               bbox=(0.2, 0.7, 0.6, 0.8), source="paddleocr"),
    SenseEvent(Modality.VOICE_ACTIVITY, "voice", 1.0,
               start=0.0, end=2.5, source="silero-vad-onnx"),
    SenseEvent(Modality.SPEECH, "speech", 1.0,
               text="Read the total please", start=0.1, end=2.4,
               source="whisper"),
]

out = fuse(events)
print("grounding:", out["grounding_links"])
print("corroboration:", out["corroboration"])
print("routing:  ", [(r["decision"], r["claim"]) for r in out["routing"]])
print("summary:  ", out["summary"])
assert out["grounding_links"][0]["on_object"] == "invoice"
assert out["summary"]["corroborated_claims"] == 2  # text-on-object + speech-is-voice
assert out["summary"]["accepted"] == 2  # both clear the trust-routing bar
print("OK: OCR text grounded on the invoice object")
