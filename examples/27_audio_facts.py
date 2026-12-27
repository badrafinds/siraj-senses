"""Zero-model ears: audio facts + ASR-readiness before any model.

Most ASR failures are decided before Whisper runs: silent file,
clipped-at-capture waveform, 8 kHz phone call, stereo call with one
speaker per channel. audio_facts reads the WAV container + samples
with pure stdlib and names each fix. Energy is not speech -- speech
verdicts belong to VAD.
Zero dependencies:  python3 examples/27_audio_facts.py
"""
import math
import pathlib
import struct
import sys
import tempfile
import wave

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import audio_facts, dispatch


def make_wav(samples, rate=16000, channels=1):
    f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    with wave.open(f.name, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", s) for s in samples))
    return f.name


tone = [int(16000 * math.sin(2 * math.pi * 440 * i / 16000))
        for i in range(8000)]
print("ready 16k mono:", audio_facts(make_wav(tone))["asr_ready"])

stereo = []
for s in tone:
    stereo += [s, 0]                       # one speaker, dead channel
facts = dispatch("senses_audio_facts",
                 {"audio_path": make_wav(stereo, channels=2)})
print("stereo call dead_channels:", facts["dead_channels"],
      "| split_channel_suspect:", facts["split_channel_suspect"],
      "| issues:", facts["issues"])

silent = audio_facts(make_wav([0] * 16000))
print("silent peak_dbfs:", silent["peak_dbfs"],
      "| issues:", silent["issues"])
