"""Orchestrator: one call, every sense, one fused timeline."""
from .events import SenseEvent
from .fusion import fuse


class Senses:
    def __init__(self, journal=None):
        self._eyes = None
        self._ocr = None
        self._ears = None
        self._vad = None
        self._reader = None
        self.journal = journal  # optional EventJournal: every sense remembered

    def _fuse(self, events, session=None):
        out = fuse(events)
        if self.journal is not None:
            out["journal"] = self.journal.record(events, session=session)
        return out

    def look(self, image_path, session=None):
        from .adapters.eyes import YoloEyes, PaddleOcrEyes
        self._eyes = self._eyes or YoloEyes()
        self._ocr = self._ocr or PaddleOcrEyes()
        return self._fuse(
            self._eyes.detect(image_path) + self._ocr.read(image_path),
            session=session)

    def listen(self, audio_path, language=None, session=None):
        from .adapters.ears import WhisperEars, SileroVad
        self._ears = self._ears or WhisperEars()
        self._vad = self._vad or SileroVad()
        return self._fuse(
            self._vad.segments(audio_path)
            + self._ears.transcribe(audio_path, language),
            session=session)

    def vad_segments(self, audio_path, session=None):
        """Voice-activity windows only. Silero ONNX when installed,
        otherwise the honest stdlib energy VAD (source says which)."""
        from .adapters import InstallHint
        from .adapters.ears import EnergyVad, SileroVad
        try:
            events = SileroVad().segments(audio_path)
        except InstallHint:
            events = EnergyVad().segments(audio_path)
        return self._fuse(events, session=session)

    def read_document(self, document_path, session=None, extra_events=(),
                      max_bytes=None):
        """Read a local document, fuse its TEXT event (plus any extra
        events, e.g. OCR/speech to ground in it), journal if configured.
        Returns the reader output plus "fusion" (and "journal")."""
        from .adapters.documents import MarkItDownReader
        self._reader = self._reader or MarkItDownReader()
        out = (self._reader.read(document_path) if max_bytes is None
               else self._reader.read(document_path, max_bytes))
        event = SenseEvent.from_dict(out["event"])
        out["fusion"] = self._fuse([event, *extra_events], session=session)
        if "journal" in out["fusion"]:
            out["journal"] = out["fusion"]["journal"]
        return out

    @staticmethod
    def fuse_events(events):
        return fuse(events)
