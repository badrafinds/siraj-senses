from . import load
from ..events import SenseEvent, Modality
class WhisperEars:
    def __init__(self, model="base"): self.model_name=model; self._m=None
    def transcribe(self, audio_path, language=None):
        if self._m is None:
            self._m=load("whisper","pip install openai-whisper").load_model(self.model_name)
        r=self._m.transcribe(audio_path, language=language)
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
