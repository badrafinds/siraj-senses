"""Orchestrator: one call, every sense, one fused timeline."""
from .fusion import fuse
class Senses:
    def __init__(self, journal=None):
        self._eyes=None; self._ocr=None; self._ears=None; self._vad=None
        self.journal=journal  # optional EventJournal: every sense remembered
    def _fuse(self, events, session=None):
        if self.journal is not None:
            self.journal.record(events, session=session)
        return fuse(events)
    def look(self, image_path):
        from .adapters.eyes import YoloEyes, PaddleOcrEyes
        self._eyes=self._eyes or YoloEyes(); self._ocr=self._ocr or PaddleOcrEyes()
        return self._fuse(self._eyes.detect(image_path)+self._ocr.read(image_path))
    def listen(self, audio_path, language=None):
        from .adapters.ears import WhisperEars, SileroVad
        self._ears=self._ears or WhisperEars(); self._vad=self._vad or SileroVad()
        return self._fuse(self._vad.segments(audio_path)+self._ears.transcribe(audio_path,language))
    @staticmethod
    def fuse_events(events): return fuse(events)
