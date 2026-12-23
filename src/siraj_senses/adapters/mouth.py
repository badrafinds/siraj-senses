from . import load
from ..safety import require_voice_consent
class PiperMouth:
    """Offline TTS. Server mode, if used, must stay localhost (see safety)."""
    def __init__(self, voice_path): self.voice_path=voice_path
    def speak_to_wav(self, text, out_wav):
        piper=load("piper","pip install piper-tts")
        import wave
        voice=piper.PiperVoice.load(self.voice_path)
        with wave.open(out_wav,"wb") as wf: voice.synthesize_wav(text,wf)
        return out_wav
class CosyVoiceMouth:
    """Expressive/cloning TTS behind a consent gate upstream lacks."""
    def clone_to_wav(self, text, reference_wav, speaker, consent_record, out_wav):
        require_voice_consent(speaker, consent_record)
        raise NotImplementedError("wire CosyVoice inference here; consent gate already enforced")
