"""Streaming ears: live PCM in, speech segments out — as they end.

The batch adapters answer "what was in this file?". A conversation
needs the other shape: audio arrives in chunks (microphone, socket,
file replayed in slices) and each utterance must surface the moment
the speaker pauses, ready to transcribe, without waiting for the
stream to end and without re-scanning audio already heard.

`StreamingVad` is that state machine, stdlib only: fixed 30 ms frames
of 16-bit mono PCM, an adaptive noise floor learned from quiet
frames, pre-roll so Whisper hears the first syllable, hangover so a
breath mid-sentence does not split the utterance, a minimum length
so clicks are dropped, and a maximum length so a monologue is cut
into transcribable pieces instead of buffering forever. It is honest
about being energy-based (source "streaming-energy-vad"): loud noise
fools it where Silero would not, and the event says so.

`listen_stream` wires it to a transcriber: feed chunks, get each
closed segment immediately, plus its transcript events when a
transcriber is supplied. `whisper_transcriber()` is the real one
(lazy Whisper, per-segment temp WAV, timestamps offset onto the
stream timeline); with Whisper absent it raises the usual install
hint — a segment is never dressed up as a fake transcript.
"""
import io
import math
import struct
import wave
from collections import deque
from dataclasses import dataclass, field

from .events import SenseEvent, Modality


@dataclass
class SpeechSegment:
    """One closed utterance: where it sits on the stream timeline and
    the exact PCM that produced it (pre-roll included)."""
    start: float            # seconds, first active frame
    end: float              # seconds, end of last active frame
    pcm: bytes              # 16-bit mono PCM, pre-roll + speech + tail
    sample_rate: int
    peak_rms: float
    pre_roll_s: float = 0.0  # PCM begins this long before `start`
    continued: bool = False  # cut by max_segment_s, speech carries on
    meta: dict = field(default_factory=dict)

    @property
    def duration(self):
        return round(self.end - self.start, 3)

    def to_event(self):
        return SenseEvent(
            Modality.VOICE_ACTIVITY, "voice", 0.8,
            start=round(self.start, 3), end=round(self.end, 3),
            source="streaming-energy-vad",
            meta={"sample_rate": self.sample_rate,
                  "peak_rms": round(self.peak_rms, 4),
                  "pre_roll_s": round(self.pre_roll_s, 3),
                  "continued": self.continued, **self.meta})

    def wav_bytes(self):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.sample_rate)
            w.writeframes(self.pcm)
        return buf.getvalue()

    def summary(self):
        return {"start": round(self.start, 3), "end": round(self.end, 3),
                "duration_s": self.duration,
                "peak_rms": round(self.peak_rms, 4),
                "pre_roll_s": round(self.pre_roll_s, 3),
                "continued": self.continued,
                "pcm_bytes": len(self.pcm)}


class StreamingVad:
    """Incremental voice-activity segmenter over 16-bit mono PCM.

    Feed arbitrary chunk sizes with `feed()`; each call returns the
    segments that closed while consuming that chunk (usually none).
    `flush()` ends the stream and closes any open segment. Results
    depend only on the audio, never on how it was chunked.
    """

    def __init__(self, sample_rate=16000, frame_ms=30, hangover_s=0.45,
                 pre_roll_s=0.15, min_segment_s=0.15,
                 max_segment_s=30.0, threshold_ratio=4.0, min_rms=0.01):
        if sample_rate <= 0:
            raise ValueError("sample_rate must be positive")
        self.sample_rate = sample_rate
        self.frame_samples = max(1, int(sample_rate * frame_ms / 1000))
        self.frame_s = self.frame_samples / sample_rate
        self.hangover_frames = max(1, round(hangover_s / self.frame_s))
        self.pre_roll_frames = max(0, round(pre_roll_s / self.frame_s))
        self.min_segment_s = min_segment_s
        self.max_segment_s = max_segment_s
        self.threshold_ratio = threshold_ratio
        self.min_rms = min_rms
        self._buf = b""
        self._frame_index = 0
        self._floor = min_rms / threshold_ratio  # threshold starts at min_rms
        self._pre_roll = deque(maxlen=self.pre_roll_frames or 1)
        self._open = None  # dict: start_frame, pcm bytearray, peak, silent

    @property
    def threshold_rms(self):
        return max(self.min_rms, self._floor * self.threshold_ratio)

    def feed(self, pcm):
        """Consume a chunk of 16-bit mono PCM; return closed segments."""
        if len(pcm) % 2:
            raise ValueError("PCM chunk must be whole 16-bit samples")
        self._buf += pcm
        frame_bytes = self.frame_samples * 2
        closed = []
        while len(self._buf) >= frame_bytes:
            frame, self._buf = self._buf[:frame_bytes], self._buf[frame_bytes:]
            closed += self._frame(frame)
        return closed

    def flush(self):
        """End of stream: score the partial tail frame, close open speech."""
        closed = []
        if self._buf:
            tail, self._buf = self._buf, b""
            closed += self._frame(tail)
        if self._open is not None:
            seg = self._close(continued=False)
            if seg is not None:
                closed.append(seg)
        return closed

    def _frame(self, frame):
        samples = struct.unpack(f"<{len(frame) // 2}h", frame)
        rms = (math.sqrt(sum(s * s for s in samples) / len(samples)) / 32768.0
               if samples else 0.0)
        index = self._frame_index
        self._frame_index += 1
        active = rms >= self.threshold_rms
        closed = []
        if self._open is None:
            if active:
                pre = list(self._pre_roll) if self.pre_roll_frames else []
                self._open = {
                    "start_frame": index, "last_active": index,
                    "pcm": bytearray(b"".join(pre) + frame),
                    "pre_roll_frames": len(pre), "peak": rms, "silent": 0}
                self._pre_roll.clear()
            else:
                # Learn the room from quiet frames only, slowly, so a
                # loud onset is never mistaken for the noise floor.
                self._floor = 0.98 * self._floor + 0.02 * rms
                if self.pre_roll_frames:
                    self._pre_roll.append(frame)
            return closed
        seg = self._open
        seg["pcm"] += frame
        seg["peak"] = max(seg["peak"], rms)
        if active:
            seg["last_active"] = index
            seg["silent"] = 0
        else:
            seg["silent"] += 1
        span_s = (index - seg["start_frame"] + 1) * self.frame_s
        if span_s >= self.max_segment_s:
            done = self._close(continued=active)
            if done is not None:
                closed.append(done)
            if active:  # monologue: next piece starts on the next frame
                self._open = {"start_frame": index + 1,
                              "last_active": index, "pcm": bytearray(),
                              "pre_roll_frames": 0, "peak": 0.0,
                              "silent": 0}
        elif seg["silent"] >= self.hangover_frames:
            done = self._close(continued=False)
            if done is not None:
                closed.append(done)
        return closed

    def _close(self, continued):
        seg, self._open = self._open, None
        start = seg["start_frame"] * self.frame_s
        end = (seg["last_active"] + 1) * self.frame_s
        if end - start < self.min_segment_s:
            return None  # a click, not an utterance
        return SpeechSegment(
            start=start, end=end, pcm=bytes(seg["pcm"]),
            sample_rate=self.sample_rate, peak_rms=seg["peak"],
            pre_roll_s=seg["pre_roll_frames"] * self.frame_s,
            continued=continued,
            meta={"threshold_rms": round(self.threshold_rms, 4)})


def listen_stream(chunks, sample_rate=16000, transcriber=None, vad=None):
    """Yield utterances from a PCM chunk iterator as each one closes.

    Yields {"type": "segment", "segment": SpeechSegment, "event": ...}
    and, when `transcriber(segment) -> list[SenseEvent]` is given,
    follows it with {"type": "transcript", "segment": ..., "events":
    [...]} whose timestamps sit on the stream timeline.
    """
    vad = vad or StreamingVad(sample_rate=sample_rate)
    for chunk in chunks:
        for segment in vad.feed(chunk):
            yield from _emit(segment, transcriber)
    for segment in vad.flush():
        yield from _emit(segment, transcriber)


def _emit(segment, transcriber):
    yield {"type": "segment", "segment": segment,
           "event": segment.to_event()}
    if transcriber is not None:
        yield {"type": "transcript", "segment": segment,
               "events": transcriber(segment)}


def whisper_transcriber(model="base", language=None):
    """Real transcriber for listen_stream: Whisper per closed segment.

    Lazy — the model loads on the first segment, and a missing
    openai-whisper raises InstallHint instead of inventing text.
    Whisper timestamps are relative to the segment WAV (pre-roll
    included); they are shifted onto the stream timeline here.
    """
    from .adapters.ears import WhisperEars
    ears = WhisperEars(model)

    def transcribe(segment):
        import os
        import tempfile
        fd, path = tempfile.mkstemp(suffix=".wav")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(segment.wav_bytes())
            events = ears.transcribe(path, language)
        finally:
            os.unlink(path)
        offset = segment.start - segment.pre_roll_s
        for e in events:
            if e.start is not None:
                e.start = round(offset + e.start, 3)
            if e.end is not None:
                e.end = round(offset + e.end, 3)
        return events

    return transcribe


def wav_chunks(path, chunk_ms=100):
    """Replay a 16-bit PCM WAV as a live stream: (sample_rate, chunks).

    Stereo is downmixed to mono. Raises FileNotFoundError for a
    missing file and ValueError for a non-WAV / non-16-bit file, so
    callers can return those as error data, never a traceback.
    """
    try:
        with wave.open(str(path), "rb") as w:
            channels, width, rate = (w.getnchannels(), w.getsampwidth(),
                                     w.getframerate())
            raw = w.readframes(w.getnframes())
    except wave.Error as e:
        raise ValueError(f"streaming ears need a WAV file ({e})") from e
    if width != 2:
        raise ValueError(
            f"streaming ears need 16-bit PCM WAV, got sampwidth={width}")
    if channels > 1:
        samples = struct.unpack(f"<{len(raw) // 2}h", raw)
        mono = [int(sum(samples[i:i + channels]) / channels)
                for i in range(0, len(samples) - channels + 1, channels)]
        raw = struct.pack(f"<{len(mono)}h", *mono)
    step = max(2, int(rate * chunk_ms / 1000) * 2)
    return rate, [raw[i:i + step] for i in range(0, len(raw), step)]
