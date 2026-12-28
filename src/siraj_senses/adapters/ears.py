import math
import struct
import wave

from . import load
from ..events import SenseEvent, Modality
class WhisperEars:
    def __init__(self, model="base"): self.model_name=model; self._m=None
    def transcribe(self, audio_path, language=None, initial_prompt=None):
        if self._m is None:
            self._m=load("whisper","pip install openai-whisper").load_model(self.model_name)
        # initial_prompt only when the caller's context guard
        # approved carry; None = hard reset, never seed a decode
        # with a looped/untrusted/long-pause-separated previous.
        kw={"initial_prompt":initial_prompt} if initial_prompt else {}
        r=self._m.transcribe(audio_path, language=language, **kw)
        return [SenseEvent(Modality.SPEECH,"speech",1.0,text=s["text"].strip(),
                           start=s["start"],end=s["end"],source="whisper",
                           meta={"language":r.get("language")}) for s in r.get("segments",[])]
class SileroVad:
    """ONNX path only (audit caution: avoid TorchScript .jit)."""
    def segments(self, audio_path):
        vad=load("silero_vad","pip install silero-vad")
        model=vad.load_silero_vad(onnx=True)
        wav=vad.read_audio(audio_path)
        return [SenseEvent(Modality.VOICE_ACTIVITY,"voice",1.0,
                           start=s["start"]/16000,end=s["end"]/16000,source="silero-vad-onnx")
                for s in vad.get_speech_timestamps(wav,model)]

class EnergyVad:
    """Stdlib fallback voice-activity detector: frame RMS energy over a
    16-bit PCM WAV, adaptive threshold from the noise floor. No model,
    no download — weaker than Silero (loud noise fools it), and the
    event source says so honestly ("energy-vad-stdlib"). It exists so
    `listen` pipelines and tests work before any model is installed."""

    def __init__(self, frame_ms=30, min_segment_s=0.15, merge_gap_s=0.3,
                 threshold_ratio=4.0, min_rms=0.01):
        self.frame_ms = frame_ms
        self.min_segment_s = min_segment_s
        self.merge_gap_s = merge_gap_s
        self.threshold_ratio = threshold_ratio
        self.min_rms = min_rms

    def segments(self, audio_path):
        try:
            with wave.open(str(audio_path), "rb") as w:
                channels, width, rate, n = (w.getnchannels(),
                                            w.getsampwidth(),
                                            w.getframerate(), w.getnframes())
                raw = w.readframes(n)
        except wave.Error as e:
            raise ValueError(
                f"energy VAD needs a WAV file ({e}); "
                "install silero-vad for other formats") from e
        if width != 2:
            raise ValueError(
                f"energy VAD needs 16-bit PCM WAV, got sampwidth={width}; "
                "install silero-vad for other formats")
        samples = struct.unpack(f"<{len(raw) // 2}h", raw)
        if channels > 1:  # downmix by averaging channels
            samples = tuple(
                sum(samples[i:i + channels]) / channels
                for i in range(0, len(samples) - channels + 1, channels))
        frame = max(1, int(rate * self.frame_ms / 1000))
        rms = []
        for i in range(0, len(samples), frame):
            chunk = samples[i:i + frame]
            rms.append(math.sqrt(sum(s * s for s in chunk) / len(chunk))
                       / 32768.0)
        if not rms:
            return []
        floor = sorted(rms)[len(rms) // 10]  # 10th percentile ~ noise
        threshold = max(self.min_rms, floor * self.threshold_ratio)
        active = [r >= threshold for r in rms]
        spans, start = [], None
        for i, on in enumerate(active):
            if on and start is None:
                start = i
            elif not on and start is not None:
                spans.append([start, i])
                start = None
        if start is not None:
            spans.append([start, len(active)])
        frame_s = frame / rate
        merged = []
        for span in spans:
            if merged and (span[0] - merged[-1][1]) * frame_s <= self.merge_gap_s:
                merged[-1][1] = span[1]
            else:
                merged.append(span)
        return [SenseEvent(
                    Modality.VOICE_ACTIVITY, "voice", 0.8,
                    start=round(a * frame_s, 3), end=round(b * frame_s, 3),
                    source="energy-vad-stdlib",
                    meta={"sample_rate": rate,
                          "peak_rms": round(max(rms[a:b]), 4),
                          "threshold_rms": round(threshold, 4)})
                for a, b in merged
                if (b - a) * frame_s >= self.min_segment_s]
