from . import load
from ..safety import require_voice_consent
from ..voices import check_voice
class PiperMouth:
    """Offline TTS. Server mode, if used, must stay localhost (see safety).

    The voice's own MODEL_CARD license is enforced here, before Piper
    loads: commercial=True refuses non-commercial/unknown voices."""
    def __init__(self, voice_path): self.voice_path=voice_path
    def speak_to_wav(self, text, out_wav, commercial=False):
        verdict=check_voice(self.voice_path, commercial=commercial)
        piper=load("piper","pip install piper-tts")
        import wave
        voice=piper.PiperVoice.load(self.voice_path)
        with wave.open(out_wav,"wb") as wf: voice.synthesize_wav(text,wf)
        return {"wav": out_wav, "voice": verdict["voice"]["name"],
                "license": verdict["voice"]["license_name"]}
class CosyVoiceMouth:
    """Expressive/cloning TTS behind a consent gate upstream lacks."""
    def clone_to_wav(self, text, reference_wav, speaker, consent_record, out_wav):
        require_voice_consent(speaker, consent_record)
        raise NotImplementedError("wire CosyVoice inference here; consent gate already enforced")
