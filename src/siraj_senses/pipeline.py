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
        """Eyes, degrading honestly: header facts always (pure
        stdlib, zero models), YOLO detections and PaddleOCR text
        when installed, a named install hint for whichever sense
        is missing -- never a fabricated detection, never an
        all-or-nothing failure because one model is absent."""
        from .adapters import InstallHint
        from .adapters.eyes import YoloEyes, PaddleOcrEyes
        from .imaging import image_facts
        facts = image_facts(image_path)      # missing file raises
        self._eyes = self._eyes or YoloEyes()
        self._ocr = self._ocr or PaddleOcrEyes()
        events, hints, ran = [], [], []
        for sense, run in (("yolo", lambda: self._eyes.detect(image_path)),
                           ("paddleocr", lambda: self._ocr.read(image_path))):
            try:
                events += run(); ran.append(sense)
            except InstallHint as e:
                hints.append({"sense": sense, "hint": str(e)})
        out = {"image": facts, "senses_ran": ran,
               "fusion": self._fuse(events, session=session)}
        if hints:
            out["missing_senses"] = hints
        if "journal" in out["fusion"]:
            out["journal"] = out["fusion"]["journal"]
        return out

    def listen(self, audio_path, language=None, session=None):
        """Ears, degrading honestly like look(): audio facts always
        (pure stdlib, zero models, crest-aware gain suggestion
        inside), Silero VAD when installed else the stdlib energy
        VAD (source named), Whisper when installed, a named pip
        hint per missing sense -- never all-or-nothing, never a
        fabricated transcript. Pre-ASR gate: digital silence is
        never handed to Whisper (that is where it hallucinates);
        the gate is named in "gates" instead."""
        from .adapters import InstallHint
        from .adapters.ears import EnergyVad, SileroVad, WhisperEars
        from .audio import audio_facts
        facts = audio_facts(audio_path)      # missing file raises
        self._ears = self._ears or WhisperEars()
        self._vad = self._vad or SileroVad()
        events, hints, ran, gates = [], [], [], []
        try:
            events += self._vad.segments(audio_path)
            ran.append("silero-vad")
        except InstallHint as e:
            hints.append({"sense": "silero-vad", "hint": str(e)})
            try:
                events += EnergyVad().segments(audio_path)
                ran.append("energy-vad-stdlib")
            except (ValueError, EOFError) as ve:
                hints.append({"sense": "energy-vad-stdlib",
                              "hint": str(ve)})
        if "digital_silence_nothing_to_transcribe" in facts["issues"]:
            gates.append({"gate": "pre_asr",
                          "reason": "digital_silence_whisper_not_run_"
                                    "nothing_to_transcribe"})
        else:
            try:
                events += self._ears.transcribe(audio_path, language)
                ran.append("whisper")
            except InstallHint as e:
                hints.append({"sense": "whisper", "hint": str(e)})
        out = {"audio": facts, "senses_ran": ran,
               "fusion": self._fuse(events, session=session)}
        if hints:
            out["missing_senses"] = hints
        if gates:
            out["gates"] = gates
        if "journal" in out["fusion"]:
            out["journal"] = out["fusion"]["journal"]
        return out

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

    def listen_stream_file(self, audio_path, chunk_ms=100,
                           transcribe=False, language=None, session=None,
                           stakes="normal"):
        """Replay a WAV as a live stream: utterances close as the
        speaker pauses, each optionally Whisper-transcribed on the
        spot. Missing Whisper = segments + install hint, never a
        fabricated transcript. Fused (and journaled) like listen()."""
        from .adapters import InstallHint
        from .streaming import listen_stream, wav_chunks, whisper_transcriber
        rate, chunks = wav_chunks(audio_path, chunk_ms)
        segments, events, guards, hint = [], [], [], None
        transcriber = None
        if transcribe:
            import importlib.util
            if importlib.util.find_spec("whisper") is None:
                hint = ("pip install openai-whisper  # segments below "
                        "are real; no transcript was fabricated")
            else:
                transcriber = whisper_transcriber(language=language)
        try:
            for item in listen_stream(chunks, sample_rate=rate,
                                      transcriber=transcriber,
                                      stakes=stakes):
                if item["type"] == "segment":
                    segments.append(item["segment"].summary())
                    events.append(item["event"])
                else:
                    events += item["events"]
                    guards.append(item["guard"])
        except InstallHint as e:
            hint = str(e)
        out = {"sample_rate": rate, "chunk_ms": chunk_ms,
               "segments": segments, "guards": guards,
               "transcribed": transcribe and hint is None,
               "fusion": self._fuse(events, session=session)}
        if hint:
            out["hint"] = hint
        if "journal" in out["fusion"]:
            out["journal"] = out["fusion"]["journal"]
        return out

    def read_document(self, document_path, session=None, extra_events=(),
                      max_bytes=None):
        """Read a local document, degrading honestly like look():
        container facts always (zero models), MarkItDown Markdown
        when installed, a named pip hint when not -- never
        fabricated Markdown. Pre-parse gate: parse_ready=false
        (encrypted PDF, zip-bomb shape, encrypted entries, empty)
        refuses BEFORE the parser inflates anything, facts and
        the named issues returned instead. On success the TEXT
        event fuses (plus extra events) and journals as before;
        refused/missing still fuses extra_events so grounding
        work is not lost. Local-file/extension/size refusals
        raise DocumentRefused exactly as before."""
        from .adapters import InstallHint
        from .adapters.documents import (DEFAULT_MAX_BYTES,
                                         MarkItDownReader,
                                         _check_local_file)
        from .docfacts import document_facts
        cap = DEFAULT_MAX_BYTES if max_bytes is None else max_bytes
        _check_local_file(document_path, cap)   # refusals raise first
        facts = document_facts(document_path)
        if not facts["parse_ready"]:
            out = {"document": facts, "senses_ran": [],
                   "refused": True,
                   "refusal_issues": facts["issues"],
                   "fusion": self._fuse(list(extra_events),
                                        session=session)}
            if "journal" in out["fusion"]:
                out["journal"] = out["fusion"]["journal"]
            return out
        self._reader = self._reader or MarkItDownReader()
        try:
            out = self._reader.read(document_path, cap)
        except InstallHint as e:
            out = {"document": facts, "senses_ran": [],
                   "missing_senses": [{"sense": "markitdown",
                                       "hint": str(e)}],
                   "fusion": self._fuse(list(extra_events),
                                        session=session)}
            if "journal" in out["fusion"]:
                out["journal"] = out["fusion"]["journal"]
            return out
        event = SenseEvent.from_dict(out["event"])
        out["document"] = facts
        out["senses_ran"] = ["markitdown"]
        out["fusion"] = self._fuse([event, *extra_events], session=session)
        if "journal" in out["fusion"]:
            out["journal"] = out["fusion"]["journal"]
        return out

    @staticmethod
    def fuse_events(events):
        return fuse(events)
