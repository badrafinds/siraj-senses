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
import re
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


_TOKEN = re.compile(r"[a-z0-9']+")

def repetition_report(text):
    """Deterministic ASR loop detector (no model, no guessing).

    Encoder-decoder ASR fed silence/noise can fall back on its
    language-model prior and loop a phrase ("thanks for watching"
    x38). VAD gating stops most of it; this catches what slips
    through, from the text alone: a long transcript whose tokens
    are mostly repeats, or one trigram recurring again and again.
    Short/natural repetition ("very very good") never flags:
    at least 12 tokens are required. ``loop_strength`` in 0..1 is
    a routing heuristic, not a probability.
    """
    tokens = _TOKEN.findall(str(text).lower())
    n = len(tokens)
    unique_ratio = round(len(set(tokens)) / n, 4) if n else None
    trigrams = [tuple(tokens[i:i + 3]) for i in range(max(0, n - 2))]
    worst, worst_count = None, 0
    for tri in set(trigrams):
        c = trigrams.count(tri)
        if c > worst_count:
            worst, worst_count = tri, c
    loop = bool(n >= 12 and (unique_ratio <= 0.35 or worst_count >= 3))
    strength = 0.0
    if loop:
        strength = round(max(1.0 - unique_ratio,
                             min(1.0, worst_count / 4.0)), 4)
    return {"tokens": n, "unique_ratio": unique_ratio,
            "worst_trigram": " ".join(worst) if worst and worst_count > 1 else None,
            "worst_trigram_count": worst_count,
            "loop": loop, "loop_strength": strength}


def guard_transcript(segment, events, stakes="normal"):
    """Live trust decision for one closed utterance, as it closes.

    Invented combination: the segment's own VAD window corroborates
    (or contradicts) its transcript through the fusion brain --
    corroboration + conflicts + stakes routing -- and the
    repetition-loop detector above can veto acceptance even when
    VAD and ASR agree, because a looped hallucination over real
    noise agrees with VAD by construction. Decision is the worst
    of the parts: accept only when every claim accepts and no
    loop/empty transcript; verify on any conflict, loop, missed
    words, or single weak claim; abstain when claims are too weak
    to spend verification on. Never edits the transcript: the
    agent sees the words plus why not to trust them yet.
    """
    from .fusion import fuse
    speech = [e for e in events if e.modality == Modality.SPEECH]
    fused = fuse([segment.to_event(), *events], stakes=stakes)
    transcript = " ".join(e.text for e in speech if e.text)
    repetition = repetition_report(transcript)
    conflicts = list(fused["conflicts"])
    reasons = []
    if repetition["loop"]:
        conf = max((e.confidence for e in speech), default=0.0)
        conflicts.insert(0, {
            "kind": "repetition_loop",
            "claim": (f"transcript loops {repetition['worst_trigram']!r} "
                      f"x{repetition['worst_trigram_count']} "
                      f"(unique_ratio={repetition['unique_ratio']})"),
            "severity": round(conf * repetition["loop_strength"], 4),
            "modalities": ["speech"],
            "events": [e.id for e in speech],
            "action": "verify_before_acting"})
        reasons.append("repetition loop: possible ASR hallucination")
    routing = fused["routing"]
    # VAD confirms someone spoke, not that the words are right, so
    # its lift on transcript trust is capped: it can close at most
    # 20% of the remaining doubt (0.25 * vad_confidence 0.8). Raw
    # corroboration score alone would let a 0.3-confidence mumble
    # "accept" on VAD strength -- that conflation is the bug this
    # cap exists to prevent.
    speech_conf = max((e.confidence for e in speech), default=0.0)
    effective = round(speech_conf + (1.0 - speech_conf) * 0.2, 4) \
        if speech else 0.0
    from .routing import _bar_for, VERIFY_FRACTION
    bar = _bar_for(stakes)
    if not speech or not transcript.strip():
        decision = "verify"
        reasons.append("voice activity closed with no transcript: "
                       "words may have been missed")
    elif repetition["loop"] or conflicts:
        decision = "verify"
        if conflicts and not repetition["loop"]:
            reasons.append(f"{len(conflicts)} conflict(s), worst "
                           f"{conflicts[0]['kind']}")
    elif (routing and all(r["decision"] == "accept" for r in routing)
          and effective >= bar):
        decision = "accept"
        reasons.append(f"VAD corroborates, capped trust {effective} "
                       f">= bar {bar}")
    elif effective >= bar * VERIFY_FRACTION:
        decision = "verify"
        reasons.append(f"capped trust {effective} in abstention band "
                       f"for bar {bar}")
    elif routing:
        decision = "abstain"
        reasons.append(f"capped trust {effective} below verify floor")
    else:
        decision = "verify"
        reasons.append("transcript with no corroborating claim")
    return {"decision": decision, "stakes": stakes,
            "start": round(segment.start, 3),
            "end": round(segment.end, 3),
            "transcript": transcript, "reasons": reasons,
            "speech_confidence": speech_conf,
            "effective_score": effective, "bar": bar,
            "repetition": repetition,
            "corroboration": fused["corroboration"],
            "conflicts": conflicts, "routing": routing}



_DIGIT_WORDS = {"zero", "oh", "one", "two", "three", "four", "five",
                "six", "seven", "eight", "nine"}
# Standalone numeric span: digits (optionally grouped by space,
# comma, dot, dash or slash) not glued to letters -- "Q3"/"v2"
# are vocabulary, "42"/"1,250.50"/"555-0134" are values.
_NUMERIC_SPAN = re.compile(
    r"(?<![A-Za-z0-9])[$€£]?\d[\d ,.\-/]*\d(?![A-Za-z0-9])"
    r"|(?<![A-Za-z0-9])[$€£]?\d(?![A-Za-z0-9])")


def prompt_digit_census(text):
    """Census + mask the numbers a carried prompt would smuggle.

    A prompt is transcript-shaped conditioning: the decoder
    writes the spelling it was given even when the speaker said
    something else, so a wrong digit in the carried prompt
    primes the same wrong digit in the next window -- context
    must not smuggle a number past the ear. Names and style are
    what carry is for; values are what the next decode must
    hear for itself. This census finds standalone numeric spans
    (plain numbers, amounts with grouping/decimal/currency,
    identifier-length grouped digits) and spelled digit-word
    runs of 3+ (a readback: "four seven two nine"), classifies
    each, and returns the text with those spans removed and
    spaces collapsed. Digits glued to letters (``Q3``, ``v2``)
    are vocabulary and stay; single digit words ("one more")
    are language and stay. Values are never echoed -- spans
    report class and digit count only.
    """
    text = str(text or "")
    spans = []
    for m in _NUMERIC_SPAN.finditer(text):
        raw = m.group(0).strip(" ,.-/")
        digits = sum(ch.isdigit() for ch in raw)
        if digits >= 7:
            kind = "identifier"
        elif any(ch in raw for ch in ".,") or raw[:1] in "$€£":
            kind = "amount"
        else:
            kind = "number"
        spans.append({"start": m.start(), "end": m.end(),
                      "class": kind, "digits": digits})
    words = list(re.finditer(r"[A-Za-z]+", text))
    run = []
    for w in words + [None]:
        if w is not None and w.group(0).lower() in _DIGIT_WORDS:
            run.append(w)
            continue
        if len(run) >= 3:
            spans.append({"start": run[0].start(),
                          "end": run[-1].end(),
                          "class": "spelled_identifier",
                          "digits": len(run)})
        run = []
    spans.sort(key=lambda sp: sp["start"])
    kept, pos = [], 0
    for sp in spans:
        if sp["start"] < pos:  # overlap: first span wins
            continue
        kept.append(text[pos:sp["start"]])
        pos = sp["end"]
    kept.append(text[pos:])
    masked = re.sub(r"\s{2,}", " ", "".join(kept)).strip()
    masked = re.sub(r"\s+([,.;:!?])", r"\1", masked)
    return {"masked_text": masked,
            "masked_digits": sum(sp["digits"] for sp in spans),
            "spans": [{"class": sp["class"],
                       "digits": sp["digits"]} for sp in spans],
            "classes": sorted({sp["class"] for sp in spans})}



def _is_overlapped(item, tolerance):
    """Two voices in one turn, per diarization evidence.

    Explicit evidence always counts: ``overlap=True`` or a
    ``speakers`` list naming 2+ distinct speakers. A measured
    ``overlap_ratio`` counts only above ``tolerance`` -- a
    200 ms backchannel ("mm-hm") over a 4 s turn is not two
    voices blended into the transcript, and resetting for it
    would throw away good context at every acknowledgement.
    """
    if item.get("overlap"):
        return True
    speakers = item.get("speakers")
    if speakers and len({str(s) for s in speakers}) > 1:
        return True
    ratio = item.get("overlap_ratio")
    return ratio is not None and float(ratio) > tolerance


_ESCROW_CONTINUER = {"mhmm", "mm-hmm", "mm-hm", "mhm",
                     "uh-huh", "mm hm", "mm hmm", "uh huh"}
_ESCROW_CORRECTION = {"uh-uh", "nuh-uh", "mm-mm", "no",
                      "uh uh", "nuh uh", "mm mm"}
_ESCROW_FILLER = {"uh", "um", "er", "erm"}
_REPAIR_OPEN = {"huh", "what", "pardon", "sorry", "eh"}
_REPAIR_CATEGORY = {"who", "where", "when", "which",
                    "why", "how", "which one"}


def _escrow_gate(text):
    """Classify a trivial turn's text for escrow.

    Pure continuers (mhmm, uh-huh) are reception
    feedback; negative forms (uh-uh, nuh-uh, mm-mm,
    no) are corrections -- evidence about the probe,
    not feedback; hesitation fillers (uh, um) are
    neither. Ambiguous tokens (yeah, okay, right --
    agreement, answer or continuer by prosody) and
    anything unrecognised stay "unknown": never
    punish what we cannot classify. Lookup only.
    """
    t = " ".join(str(text or "").strip().lower()
                 .strip(".,!?;:").split())
    if t in _ESCROW_CONTINUER:
        return "continuer"
    if t in _ESCROW_CORRECTION:
        return "correction"
    if t in _ESCROW_FILLER:
        return "filler"
    return "unknown"


def _repair_grade(text):
    """Grade a repair initiator by specificity, lookup only.

    Open-class initiators (huh?, what?, pardon?) flag
    trouble without locating it; category-specific ones
    (who? where? when? which one?) locate a slot;
    corrections (uh-uh, no) reject the tail outright.
    Anything else is not a graded repair initiator.
    """
    t = " ".join(str(text or "").strip().lower()
                 .strip(".,!?;:").split())
    if t in _REPAIR_OPEN:
        return "open"
    if t in _REPAIR_CATEGORY:
        return "category"
    if t in _ESCROW_CORRECTION:
        return "correction"
    return None


_OFFER_PREFIXES = (("do", "you", "mean"),
                   ("you", "mean"))
_OFFER_STOPWORDS = {"the", "a", "an", "it", "that",
                    "this", "is", "was", "are", "to",
                    "of", "in", "on", "at"}


def _repair_offer(text):
    """Candidate tokens of a restricted offer, or None.

    A restricted offer ("you mean the red car?")
    proposes a candidate understanding and invites
    confirmation -- the most specific repair
    initiator, and the most helpful. Detection is
    fixed-prefix only ("you mean" / "do you mean"
    with at least one candidate token after it),
    never semantic inference; anything else is not
    an offer here.
    """
    toks = [t.strip(".,!?;:\"'()[]")
            for t in str(text or "").lower().split()]
    toks = [t for t in toks if t]
    for prefix in _OFFER_PREFIXES:
        n = len(prefix)
        if tuple(toks[:n]) == prefix and len(toks) > n:
            # Function words carry no candidate content:
            # "the" alone must never confirm a guess.
            cand = {t for t in toks[n:]
                    if t not in _OFFER_STOPWORDS}
            return cand or None
    return None


def _tokens(text):
    return {t.strip(".,!?;:\"'()[]")
            for t in str(text or "").lower().split()
            if t.strip(".,!?;:\"'()[]")}


def context_carry_plan(history, max_gap_s=1.5, max_prompt_chars=200,
                       speaker_return_max_gap_s=30.0,
                       mask_prompt_digits=True,
                       overlap_tolerance=0.1,
                       reanchor_window_s=0.8,
                       reanchor_max_duration_s=1.0,
                       reanchor_prompt_ratio=0.5,
                       boundary_fragility_s=0.1,
                       boundary_solid_s=0.5,
                       soft_bank_decay=True,
                       soft_admission_margin=0.0,
                       soft_flap_penalty=0.0,
                       soft_tenure_hangover_s=0.0,
                       soft_reuse_split=False,
                       soft_challenger_probation=False,
                       soft_probe_credit=False,
                       soft_ticket_decay=False,
                       soft_flap_one_cut=False,
                       soft_single_clock_waiver=False,
                       soft_flap_two_arming=False,
                       soft_flap_keep_priced=False,
                       soft_flap_two_half_life=False,
                       soft_flap_cause_tagged=False,
                       soft_probe_workload=False,
                       soft_probe_cumulative=False,
                       soft_probe_allowance=0.0,
                       soft_probe_drain=False,
                       soft_probe_escrow=False,
                       soft_probe_escrow_content_gate=False,
                       soft_probe_correction_charge=False,
                       soft_probe_repair_grading=False,
                       soft_probe_repair_escalation=False,
                       soft_probe_repair_trajectory=False,
                       soft_probe_repair_offer=False,
                       soft_probe_repair_offer_overlap=False,
                       soft_probe_repair_offer_overlap_rarity=False,
                       soft_probe_repair_offer_overlap_priming=False,
                       soft_probe_repair_offer_overlap_prime_recency=False,
                       soft_probe_repair_offer_overlap_prime_interference=False):
    """Trust-gated context carry: what may seed the next decode.

    Encoder-decoder ASR decodes each window conditioned on the
    previous text (Whisper: last ~223 tokens as prompt). That
    keeps names/punctuation consistent across a split sentence --
    and lets one bad window poison every later one: a looped
    phrase fed back as prompt is a phrase the model writes again.
    The known guardrail is time: a gap over ~1.5 s is a hard
    context boundary. Time alone is not enough, so this plan
    gates carry on trust as well as time, in precedence order:

    1. empty previous transcript -- nothing to seed, and the
       chain does not reach back across it;
    2. looped previous transcript -- never seeds the next decode,
       not even a continued piece of the same utterance;
    3. continued previous segment (cut by max length mid-speech)
       -- always carries: it is the same sentence;
    4. gap over ``max_gap_s`` -- long pause, hard reset;
    5. previous guard decision other than ``accept`` (when a
       decision is supplied) -- untrusted text does not seed;
    6. otherwise carry a tail-capped prompt (word-boundary cut).

    Speaker-scoped carry bank (optional ``speaker`` per item,
    from diarization): another person's words must not prime
    this speaker, so a known speaker change resets -- unless
    the incoming speaker spoke before, in which case their own
    last trusted tail is restored from the bank when it is no
    older than ``speaker_return_max_gap_s`` (A-B-A conversation
    keeps A's names/spelling without ever seeding B with A's
    words, or A with B's). A looped, untrusted or empty turn
    evicts that speaker's bank entry, so poison cannot be
    restored later. One side labelled and the other not resets
    (``speaker_unknown``): sameness cannot be proved. A
    continued segment outranks a label change -- it is the
    same utterance cut mid-speech, so a differing label there
    is diarization noise, not a new person. Unlabelled
    histories behave exactly as before.

    Prompt digit-masking (``mask_prompt_digits``, default on):
    a carried prompt keeps names/style but not values -- see
    :func:`prompt_digit_census`. A wrong digit primed into the
    next decode is a number the ear never heard. The one
    exception is a continued utterance: it is the same
    sentence cut mid-speech, its digits are part of it, and a
    loop there already reset above. Entries report
    ``prompt_digits_masked`` / ``prompt_digit_classes``.

    Overlap guard (optional ``overlap`` / ``speakers`` /
    ``overlap_ratio`` per item, from diarization): overlapped
    speech is where ASR blends two voices into one plausible
    wrong sentence or drops the quieter one, so an overlapped
    turn is two people's words wearing one label. It never
    seeds the next decode (``overlap_previous``), an overlapped
    incoming turn is never primed -- not even by its own
    speaker's banked tail (``overlap_incoming``) -- and it
    never enters the carry bank. Unlike a loop it does not
    evict the bank either: the speaker's earlier clean tail is
    still theirs, only this blended turn is unusable. The one
    path overlap does not block is a speaker-return restore,
    whose seed is the incoming speaker's own clean banked tail,
    not the overlapped turn. A measured ``overlap_ratio`` at
    or below ``overlap_tolerance`` (default 0.1) is treated as
    backchannel, not blend; explicit ``overlap=True`` or 2+
    named ``speakers`` always count.

    Boundary-fragility guard (optional ``boundary_flip_s`` per
    item): word-to-speaker assignment flips when the diarization
    boundary crosses the word's midpoint, so the distance the
    boundary must move to hand the turn to the other speaker,
    ``|boundary - midpoint|``, measures how fragile the label
    is -- a short reply beside a boundary can flip on a 30 ms
    shift while solid words sit 0.6 s+ away. A turn whose
    ``boundary_flip_s`` is at or below ``boundary_fragility_s``
    (default 0.1) is fragile: no speaker-return restore onto it
    (``boundary_fragile``), it never banks and does not evict,
    and it seeds the next decode at the re-anchor-scaled cap.
    Unlike the re-anchor guard this needs no preceding overlap
    and no short duration -- the measured flip distance is the
    evidence. Blind spot, stated plainly: a turn the diarizer
    missed entirely has no nearby boundary, so its flip
    distance looks large and this guard cannot see it; overlap
    and re-anchor guards cover part of that hole. Items without
    ``boundary_flip_s`` are unaffected.

    Fragility-weighted cap: fragility is a distance, not a
    switch, so between ``boundary_fragility_s`` and
    ``boundary_solid_s`` (default 0.5 -- solid words measured
    0.59 s+) a labelled turn is soft: probably the named
    speaker, not proof. A soft turn may still be primed and
    may still seed the next decode, but the prompt cap scales
    linearly with flip distance from ``reanchor_prompt_ratio``
    at the fragile edge to full at the solid edge -- priming
    in proportion to label evidence instead of all-or-nothing.
    A soft turn never banks as solid and does not evict a
    solid bank: that would let a maybe-other-speaker tail be
    restored later at full cap, laundering the uncertainty
    away. Instead it banks in a separate soft slot WITH its
    fragility ratio (soft-bank ratio memory): a later speaker
    return with no fresh solid tail restores the soft tail at
    a cap scaled by the stored ratio, so uncertainty survives
    the bank instead of being forgotten or forcing a total
    reset. The soft slot is proof-monotone -- a softer turn
    never downgrades a better-proved soft tail -- a solid
    turn clears it, and poison evicts both slots. Admission
    is aged, not stored (see soft-bank ageing below): a
    newcomer must beat the incumbent's effective ratio at
    its own start, so a fresher softer tail displaces an
    older stronger one once ageing has priced the incumbent
    below it, while a fresh incumbent still wins -- the
    cache-admission rule (TinyLFU) that old popularity must
    fade or it blocks every new entry forever. Ties admit:
    at equal effective proof the fresher tail is the better
    seed. Fading Schmitt admission
    (``soft_admission_margin``, default 0 = exactly the rule
    above): near the crossover, alternating soft turns could
    thrash the slot and churn the seed text on noise, the
    same chatter a Schmitt trigger's two thresholds exist
    to stop (Silero VAD: speech starts at probability 0.5,
    ends only below 0.35). With a margin, a newcomer must
    beat the incumbent's aged ratio by ``margin_eff`` --
    but the hysteresis window itself fades with the
    incumbent: ``margin_eff = margin * (1 - age/window)``,
    full for a fresh incumbent, zero at the window edge, so
    a stale incumbent can never block freshness forever (the
    delay cost of hysteresis decays with the thing it
    protects). Flap-penalty margin
    (``soft_flap_penalty``, default 0 = exactly the rule
    above): BGP route-flap damping (RFC 2439) mapped to the
    slot. Each displacement (flip) of a soft incumbent adds
    the penalty to that speaker's flap score; the score
    decays with a half-life of half the return window and
    is added to ``margin_eff``, so a slot that keeps
    flipping demands ever clearer wins while a quiet slot
    relaxes back to the fading-Schmitt base. The score is
    capped at 0.25 (the max-suppress ceiling: suppression
    can never become permanent, and a clear win always
    admits). A solid turn or poison clears the score with
    the slot it guarded. Tenure hangover
    (``soft_tenure_hangover_s``, default 0 = exactly the
    rule above): VAD min-speech-duration mapped to the
    slot. A just-banked tail has not yet proved it is the
    speaker's real tail, so while the incumbent is younger
    than the hangover a challenger must clear the bar by
    an extra ``margin_eff * (1 - age/hangover)`` -- at age
    0 that is aged + 2*margin_eff (only a clear win
    displaces a newborn incumbent), fading to the plain
    margin bar when the hangover ends, so tenure can
    never lock the slot. It prices the margin/flap bar, so
    it needs ``soft_admission_margin`` or
    ``soft_flap_penalty`` above 0; setting it alone raises
    instead of silently doing nothing. Reuse-threshold
    split (``soft_reuse_split``, default off = exactly the
    rule above): BGP damping suppresses and reuses at
    DIFFERENT thresholds, and admission alone only stops
    new churn -- a slot that already churned could still
    seed a return at its aged ratio. With the split on, a
    soft restore must also clear a reuse bar: aged ratio
    at least ``reanchor_prompt_ratio + flap_score/2``
    (score decayed to the return moment), else the tail
    still restores but primes at the floor cap only
    (``bank_reuse_demoted``) -- old churn does not seed at
    full soft proof. It prices the flap score, so it needs
    ``soft_flap_penalty`` above 0; alone it raises.
    Challenger probation (``soft_challenger_probation``,
    default off = exactly the rule above): cache-on-second-
    hit (Maggs & Sitaraman's doorkeeper; SLRU probation)
    mapped to the tenure bar. A challenger turned away
    ONLY by the tenure extra -- it cleared the plain
    margin/flap bar -- is remembered as pending for that
    speaker; if the same speaker's next soft turn also
    clears the plain bar, that second reference promotes
    it past the hangover (two consecutive soft turns are
    evidence, one is noise). A soft turn that fails the
    plain bar, a solid turn, or poison clears the ticket,
    so probation can never be banked across a reset. It
    prices the tenure extra, so it needs
    ``soft_tenure_hangover_s`` above 0; alone it raises.
    Ticket decay (``soft_ticket_decay``, default off =
    exactly the rule above): a doorkeeper that never
    clears admits everything, and forgetting-factor
    estimators weight old evidence by 0.5**(age/half-life)
    -- so the ticket is not binary. Its waiver strength
    decays with half-life ``soft_tenure_hangover_s/2``
    from the turn that earned it, and the promotion bar
    is plain bar + tenure_extra*(1-strength): a prompt
    second turn waives nearly all the extra, a late one
    waives little and must win almost outright. A turn
    that clears the plain bar but not the decayed bar
    keeps the original ticket (its timestamp does not
    refresh -- refreshing would defeat the decay).
    Probation remembers, but it also forgets. It prices
    the ticket, so it needs ``soft_challenger_probation``;
    alone it raises.
    Half-open probe credit (``soft_probe_credit``, default
    off = exactly the rule above): a circuit breaker does
    not resume full traffic after cooldown, it admits a
    bounded probe and lets the outcome decide. A reuse-
    demoted restore is that probe (``bank_probe_started``):
    if the probed speaker's turn banks solid, recovery is
    earned -- the flap score is halved (decayed to that
    moment) and kept, gradual rather than amnesty, so the
    next soft churn still prices the remainder; if instead
    a soft turn flips the slot again, the breaker re-opens:
    score back to the 0.25 cap and the next restore demotes
    regardless of aged ratio. One probe per speaker; a
    soft turn that fails admission neither earns nor
    re-opens, and poison clears probe and re-open alike.
    It prices the reuse demotion, so it needs
    ``soft_reuse_split``; alone it raises.
    One-cut-per-round flap (``soft_flap_one_cut``, default
    off = exactly the rule above): TCP/Netflix congestion
    control cuts at most once per round trip -- drops from
    calls admitted before the last cut are one epoch, not
    many -- and RFC 2439 likewise stops a suppressed route
    accumulating penalty, so continued flapping cannot
    extend suppression. Mapped to the slot: the flap
    penalty is charged at most once per speaker-return
    round, so a burst of soft flips in one breath is one
    churn event and cannot stack the score to the cap.
    A round ends when another speaker banks (solid or
    soft) or the return window lapses since the charge;
    the next flip after that charges again, so churn
    across separate returns still compounds. An uncharged
    flip keeps the original score and timestamp -- decay
    is not refreshed either. The probe re-open above is
    a separate explicit verdict and still sets the cap.
    It prices the flap penalty, so it needs
    ``soft_flap_penalty`` above 0; alone it raises.
    Single-clock waiver budget
    (``soft_single_clock_waiver``, default off = exactly
    the rule above): correlated evidence must not be
    counted twice -- Dempster-Shafer discounting exists
    because two bodies of evidence that share a cause are
    not two independent confirmations. Ticket decay has
    the same flaw in relief form: between the earning
    turn and the second turn, the tenure extra fades with
    incumbent age AND the ticket strength decays, so one
    elapsed second buys relief from two clocks at once
    (combined relief exceeds what either clock alone
    grants). With the budget on, total relief from the
    extra at issue is capped at the larger single-clock
    relief, so the promotion bar is plain +
    min(tenure_extra_now,
    tenure_extra_at_issue*(1-strength)): whichever clock
    has done more work prices the waiver, never both.
    A prompt second turn still waives nearly all (ticket
    clock), a late one gets only the fade it waited for
    (tenure clock) -- one age, one charge. It prices the
    decaying ticket, so it needs ``soft_ticket_decay``;
    alone it raises.
    Two-flap arming (``soft_flap_two_arming``, default
    off = exactly the rule above): RFC 7196 raised the
    BGP suppress threshold because legacy damping punished
    legitimate change, and Prometheus alerts sit pending
    until the condition holds -- one breach is a blip, not
    a verdict. Mapped to the slot: the first soft-slot
    flip in a round is free and only arms a pending mark;
    the penalty charges on the second flip inside the
    same return window, so a lone flip followed by quiet
    never prices the slot while repeated churn does. The
    pending mark clears when another speaker banks, when
    the return window lapses (that flip becomes the new
    free first flip), on a solid/poison turn, and when it
    charges. Combined with one-cut, the charged round
    then caps further stacking. Without one-cut, every
    second flip charges. The probe re-open still sets
    the cap. It prices the flap penalty, so it needs
    ``soft_flap_penalty`` above 0; alone it raises.
    Keep-priced-for (``soft_flap_keep_priced``, default off
    = exactly the rule above): Prometheus ``keep_firing_for``
    and the BGP hold-down timer mapped to the slot. Decay
    that starts the instant a penalty charges lets a brief
    quiet spell launder churn -- half the price is gone
    after one half-life whether or not stability was ever
    proved. With the dial on, a charged score is held at
    full price for a dwell of a quarter of the return
    window before the half-life clock starts, so quiet
    must outlast the dwell before it buys relief; after
    the dwell decay proceeds exactly as before, never a
    permanent floor (the max-suppress ceiling still caps
    the score). The probe re-open charge dwells too; the
    probe-success halving does not restart a dwell, earned
    recovery is not a new offence. It prices the flap
    penalty, so it needs ``soft_flap_penalty`` above 0;
    alone it raises.
    Two-half-life decay (``soft_flap_two_half_life``,
    default off = exactly the rule above): BGP damping
    implementations use different half-lives for reachable
    vs unreachable routes, and reputation decay exists to
    force continuous good behaviour -- idle time is not
    observed stability. Today the flap score decays at
    half-life return-window/2 whether the slot seeded
    clean returns or nobody spoke. With the dial on, a
    stretch of return-window/4 after each soft restore
    that actually seeds a return decays at the usual
    half-life (window/2), while idle stretches decay at
    half-life window, twice as slow: forgiveness is
    earned by use, not by absence. Overlapping active
    stretches merge, never double-count; a keep-priced
    dwell still holds full price first. It prices the
    flap penalty, so it needs ``soft_flap_penalty``
    above 0; alone it raises. When the
    incoming turn is itself soft, the cap is the weaker of
    the two ratios (weakest link, not a product: one boundary
    doubt should not be charged twice).

    Cause-tagged flap components
    (``soft_flap_cause_tagged``, default off = exactly the
    rule above): scoped failure attribution -- one score
    decaying at one rate forgets a verified offence as
    fast as diarization noise. A probe re-open is proof
    the slot flipped under a half-open probe; an ordinary
    flip may be label noise. With the dial on the score
    splits into components by charging cause: the
    ordinary component decays at half-life window/2, the
    probe-reopen component at half-life window, twice as
    slow -- rehabilitation without amnesia for the proved
    offence. The sum stays capped at 0.25 (components
    scale proportionally at the cap, preserving the cause
    mix); a probe re-open fills the remainder to the cap
    into the probe component; probe-success halving cuts
    the ordinary component first, so earned recovery
    forgives noise before proof. Composes with keep-priced
    dwell and two-half-life decay (the probe component's
    exponent is half the ordinary one in both). It prices
    the flap penalty, so it needs ``soft_flap_penalty``
    above 0; alone it raises.
    Workload-validated probe credit
    (``soft_probe_workload``, default off = exactly the
    rule above): a half-open probe that exercised nothing
    proves nothing -- circuit breakers need a request-
    volume floor before a success rate means anything,
    and one trivial call must not reopen the floodgates.
    Today any solid probe turn halves the flap score,
    even a 0.1 s "ok" that never exercised the slot, so
    trivial turns launder a proved offence. With the dial
    on, the halving credit scales with exercised
    workload: fraction = min(1, probe-turn duration /
    ``reanchor_max_duration_s``), credit = fraction of
    the halving. Below a quarter-workload floor the turn
    earns no credit at all and the speaker stays on
    probe for a later workload-bearing solid turn
    instead of clearing. A full-workload turn earns the
    exact old halving. With cause-tagging, a partial
    credit cuts the ordinary component only -- the
    probe-reopen component is forgiven only on a
    full-workload receipt. Entries report
    ``bank_probe_workload`` / ``bank_probe_credit`` on
    the evaluated probe turn. It prices the probe
    halving, so it needs ``soft_probe_credit``; alone it
    raises.
    Cumulative probe receipts (``soft_probe_cumulative``,
    default off = exactly the rule above): the quarter
    floor is a cliff -- repeated 0.24-workload solid
    turns earn nothing forever while one 0.25 turn
    earns, though the repeated turns exercised more.
    With the dial on, workload fractions of consecutive
    solid probe turns sum in a per-speaker ledger,
    decayed at half-life ``speaker_return_max_gap_s``/2
    between turns (CUSUM-style: small persistent
    evidence accumulates, stale evidence does not).
    Credit is paid, scaled to the decayed sum capped
    at 1.0, once the sum crosses the quarter floor; a
    sum at or above 1.0 is a full receipt and may cut
    the probe component under cause-tagging. A probe
    re-open or poisoned turn voids the ledger, so
    receipts cannot bank rehabilitation across a fresh
    offence. Entries report ``bank_probe_receipts``
    (the decayed sum) on evaluated probe turns. It
    accumulates workload fractions, so it needs
    ``soft_probe_workload``; alone it raises.
    Allowance-discounted receipts
    (``soft_probe_allowance``, default 0.0 = exactly
    the cumulative rule above): a plain sum is
    farmable by slicing -- 25 rapid 0.01-workload
    turns cross the quarter floor though each
    exercised almost nothing. CUSUM's reference
    value k is the fix: an observation adds evidence
    only by the amount it exceeds the allowance.
    Each receipt here adds
    max(0, workload - k) / (1 - k), so a turn at or
    below k contributes exactly zero even in bulk,
    genuine 0.15 turns still accumulate (0.105 each
    at k=0.05), and the normalisation keeps a
    full-workload turn worth exactly 1.0 -- the
    anti-slicing tax never prices a real receipt,
    and there is no jump at the quarter floor.
    k must stay below the quarter floor, else the
    allowance would swallow the very turns the
    ledger exists to accumulate. Entries report
    ``bank_probe_receipt_added`` (the discounted
    increment) on evaluated probe turns. It
    discounts cumulative receipts, so it needs
    ``soft_probe_cumulative``; alone it raises.
    Draining allowance (``soft_probe_drain``, default
    off = exactly the rule above): the per-receipt
    max(0, ...) above means trivial turns add zero
    but never erode banked genuine receipts, so
    padding genuine turns with trivial ones costs
    only time. True CUSUM recursion S=max(0,S+z-k)
    lets sub-k observations drain the balance. With
    the dial on the increment is signed,
    (workload-k)/(1-k), and the ledger is floored
    at 0: a 0-workload turn drains k/(1-k) (0.053
    at k=0.05), so one trivial turn can never void
    a near-full ledger, but sustained padding eats
    it. Only the probed speaker's own solid turns
    reach this ledger, so nobody else can drain
    it. Entries report the signed
    ``bank_probe_receipt_added`` (negative when
    draining) and ``bank_probe_receipt_drained``
    (the amount actually removed, after the floor).
    It drains an allowance ledger, so it needs
    ``soft_probe_allowance`` above 0; alone it
    raises.
    Escrowed drain (``soft_probe_escrow``, default
    off = exactly the draining rule above): a
    trivial turn between genuine ones is often a
    backchannel (a continuer that does not claim
    the floor), not padding, and draining punishes
    it like an attack. With the dial on, the
    drained amount is held in escrow for exactly
    one evaluated turn of the same speaker: if
    that turn is genuine (workload above the
    allowance) the escrow returns, decayed by the
    gap at the ledger half-life; if it is at or
    below the allowance the escrow forfeits and
    the new drain applies on top (and is itself
    escrowed). Alternating genuine/trivial then
    costs only decay, sustained padding still
    eats the ledger. Escrow returns at most once
    per drain, never above the amount drained,
    and dies with the ledger (probe re-open,
    poison, or credit paid). Entries report
    ``bank_probe_escrow`` (held after the turn),
    ``bank_probe_escrow_returned`` and
    ``bank_probe_escrow_forfeited`` so the
    forgiveness is never silent. It escrows a
    drain, so it needs ``soft_probe_drain``;
    alone it raises.
    Escrow content gate
    (``soft_probe_escrow_content_gate``, default
    off = escrow above exactly): escrow forgave
    any trivial turn the next genuine turn
    redeemed, including one that was a correction.
    With the gate on, the trivial turn's own text
    prices the escrow by lookup only: pure
    continuers (mhmm, uh-huh) escrow in full,
    negative/correction tokens (uh-uh, nuh-uh,
    mm-mm, no) drain permanently with no escrow
    -- a correction is evidence about the probe,
    not reception feedback -- and hesitation
    fillers (uh, um) escrow at half. Ambiguous
    yeah/okay/right and any unrecognised short
    text escrow in full as ``unknown``: never
    punish what we cannot classify. Entries
    report ``bank_probe_escrow_gate`` on turns
    that drain, so the classification is
    auditable. It gates an escrow, so it needs
    ``soft_probe_escrow``; alone it raises.
    Correction charge
    (``soft_probe_correction_charge``, default off =
    escrow content gate above exactly): a correction
    only losing its escrow treats positive evidence
    the probed tail is wrong the same as silence.
    Conversation analysis calls it other-initiated
    repair: it suspends the sequence and demands a
    fix, it is not a continuer. With the dial on, a
    correction turn during an open probe also adds
    0.0625 (a quarter of the 0.25 cap) to the
    cause-tagged probe component of the flap score,
    decaying at the probe half-life (the return
    window) under cause-tagging, so probe-success
    halving must earn past the correction too and
    repeated corrections stack to the cap. The
    charge is applied after any halving paid on the
    same turn, so a receipt cannot erase the
    correction in the step that heard it; a later
    genuine turn still earns credit normally.
    A correction outside an open probe charges
    nothing -- ordinary disagreement is not an
    offence. Entries report
    ``bank_probe_correction_charge`` (the amount
    actually added, after the cap) on charging
    turns. It prices a classified correction, so it
    needs ``soft_probe_escrow_content_gate``; alone
    it raises.
    Repair grading
    (``soft_probe_repair_grading``, default off =
    correction charge above exactly): repair
    initiators are graded by specificity
    (Dingemanse et al.: open huh?, restricted
    who?/when?, restricted offer -- ~92% of
    initiations cross-linguistically). With the dial
    on, an open-class initiator during an open probe
    charges a third of the correction charge
    (0.0208 -- huh? may be hearing trouble, so the
    floor stays small), a category-specific one two
    thirds (0.0417, it locates the trouble slot),
    a correction the full 0.0625. Open/category
    turns escrow at half like fillers (they signal
    trouble, they do not reject); continuers,
    fillers and ambiguous yeah/okay/right charge
    nothing -- grading is lookup-only on the trivial
    text, never inferred intent. Entries report
    ``bank_probe_repair_grade`` on charging turns
    beside the amount in
    ``bank_probe_correction_charge``. It grades a
    charge, so it needs
    ``soft_probe_correction_charge``; alone it
    raises.
    Repair escalation memory
    (``soft_probe_repair_escalation``, default off =
    repair grading exactly, needs it): grades are not
    priced in isolation -- a second initiator after an
    unanswered first says the trouble survived a repair
    attempt (multiple-repair sequences escalate in
    specificity, Griffiths et al. 2015). Consecutive
    graded initiators inside one open probe charge
    grade x min(2, 1 + 0.5*(n-1)): huh? pays 0.021,
    then 0.031, then 0.042 (the category rate) and
    holds there; who? reaches the full correction
    rate on its second. Still capped at the 0.25 flap
    cap
    with the amount actually added reported. A
    continuer between initiators neither resets nor
    escalates (it does not resolve trouble); a genuine
    workload-bearing turn or probe close resets the
    streak; escalation never applies outside an open
    probe. Entries report
    ``bank_probe_repair_streak`` /
    ``bank_probe_repair_multiplier`` on charging turns.
    Repair trajectory slope
    (``soft_probe_repair_trajectory``, default off =
    repair escalation exactly, needs it): a streak has
    a direction, not just a length. huh? -> who?
    (rising specificity) is cooperative narrowing --
    trouble being located -- and keeps the escalation
    multiplier; who? -> huh? (falling) is trouble
    widening past the located slot, the repair itself
    failed, and jumps one escalation step
    (x1.5 -> x2, capped); flat sequences are
    unchanged. A correction on either side of the step
    pins the multiplier at the x2 maximum -- rejection
    is already the end of the scale. Slope comes from
    grade ranks (open < category < correction) by
    lookup only, never inferred intent, and never
    lowers a charge below escalation's price. A
    continuer between initiators preserves the last
    grade, so who? mm-hmm huh? still falls; a genuine
    turn or probe close clears it with the streak.
    Entries report ``bank_probe_repair_slope``
    (rising/falling/flat/correction, None on the
    first initiator of a streak) beside the adjusted
    multiplier, so the pricing is auditable.
    Restricted-offer confirmation ledger
    (``soft_probe_repair_offer``, default off =
    repair trajectory exactly, needs it): the most
    specific initiator is a candidate understanding
    ("you mean the red car?") -- it risks a guess
    and invites confirmation, so charging it like a
    category request punishes the most helpful move
    (Clark & Brennan: a contribution completes only
    when acceptance evidence arrives; an offer is
    presentation and acceptance-evidence in one).
    An offer during an open probe (fixed prefix
    "you mean" / "do you mean" only, lookup, never
    inferred intent) charges the open rate now and
    holds the difference to the category rate in
    escrow. Uptake settles it: a following genuine
    turn sharing an exact token with the candidate
    confirms it -- escrow forfeited, never charged,
    streak closes; a following graded initiator or
    correction collects the escrow at that turn's
    slope-adjusted multiplier on top of its own
    charge -- the guess missed and trouble
    survived; a continuer or filler is no evidence
    either way and the escrow stays held; no uptake
    evidence by probe close expires it uncharged --
    silence is never billed. An offer never lowers
    a charge already banked. Entries report grade
    "offer", ``bank_probe_repair_offer_escrow``
    (held, on the offer turn) and
    ``bank_probe_repair_offer_settlement`` /
    ``bank_probe_repair_offer_settled`` (confirmed /
    collected / expired and the amount) so the
    ledger is auditable.
    Candidate-overlap weighted settlement
    (``soft_probe_repair_offer_overlap``, default off =
    offer ledger exactly, needs it): acceptance evidence
    is graded, not binary (Roque & Traum 2008, degrees
    of grounding: evidence of understanding comes in
    degrees, and material grounds by degrees). A genuine
    uptake turn repeating 1 of 3 candidate tokens is
    weaker acceptance than repeating all 3, so binary
    confirmation over-forgives a mostly-missed guess.
    With the dial on, settlement splits by overlap
    fraction f = |candidate tokens repeated| /
    |candidate tokens| (exact tokens, stopwords already
    excluded, lookup only): f of the held escrow is
    forfeited as confirmed, the remaining (1-f) is
    collected as a charge on the uptake turn (applied
    after any credit halving, so the same turn cannot
    erase it; never above the held escrow). f = 1 is
    "confirmed" and f = 0 is "expired" uncharged,
    exactly as the binary ledger -- no evidence is not
    failed evidence, only partial evidence bills the
    unconfirmed remainder. Entries report settlement
    "partial" and ``bank_probe_repair_offer_overlap``
    (f, on every genuine-uptake settlement) beside the
    collected amount, so the split is auditable.
    Rarity-weighted overlap
    (``soft_probe_repair_offer_overlap_rarity``, default
    off = overlap settlement exactly, needs it): repeating
    a rare candidate token is stronger acceptance evidence
    than repeating a common one -- chance overlap explains
    the common repeat, not the rare one (the IDF insight:
    rare terms are the discriminative ones). Each candidate
    token is weighted w = 1/(1+count), count its occurrences
    in prior turns only (never the uptake turn itself;
    lookup only), capped at the summed weight of the other
    candidate tokens so no single token exceeds half the
    candidate weight and one rare repeat cannot confirm a
    mostly-missed guess alone. Settlement splits by the
    weighted fraction f_w instead of f; a young history
    with no prior counts gives near-uniform weights and
    f_w = f. Entries report
    ``bank_probe_repair_offer_overlap_weighted`` (f_w)
    beside f, so the weighting is auditable.
    Priming-echo discount
    (``soft_probe_repair_offer_overlap_priming``, default
    off = rarity weighting exactly, needs it): rarity
    counts all prior turns equally, but a candidate token
    in the turn immediately before the offer was just
    primed -- speakers re-use a partner's recent words
    largely automatically (Pickering & Garrod 2004
    interactive alignment; Branigan et al. 2011 lexical
    alignment, stronger toward a supposed computer), so
    repeating it in uptake may echo the prime, not accept
    the guess. Such tokens carry half their rarity weight
    (before the half-candidate cap, lookup only, one turn
    back -- the turn before the offer, captured when the
    offer is made); the discount never zeroes a token, a
    uniformly primed candidate cancels out (f_w = f in a
    young history), and no pre-offer turn is rarity
    exactly. Entries report
    ``bank_probe_repair_offer_primed`` (sorted primed
    candidate tokens) beside f_w.
    Prime-recency gradient
    (``soft_probe_repair_offer_overlap_prime_recency``,
    default off = priming exactly, needs it): priming is
    not binary one-turn-back -- the lexical boost decays
    with lag while abstract priming persists (Branigan
    et al. 2008: lexical enhancement is short-lived,
    priming itself long-lived; Rodd et al. 2016:
    word-meaning priming decays very rapidly), so a token
    two or three turns back is primed weaker, not
    unprimed, and the old cliff repriced discontinuously
    as turns slid. A candidate token last seen d turns
    before the offer (bounded lookback of 4 turns,
    nearest occurrence only, captured when the offer is
    made) carries multiplier 1 - 0.5**d of its rarity
    weight: d=1 is x0.5 exactly as priming, d=2 x0.75,
    d=3 x0.875, d=4 x0.9375; older is undiscounted.
    Repeated priming cannot stack below the d=1 floor.
    Entries report
    ``bank_probe_repair_offer_prime_distances``
    ({token: d} for candidate tokens in the lookback)
    beside the primed list, which then names every
    lookback token; no token in the lookback is priming
    exactly.
    Interference-weighted recency
    (``soft_probe_repair_offer_overlap_prime_interference``,
    default off = prime-recency exactly, needs it): the
    gradient counts turns, but lag in the priming
    literature is intervening material, not turn count --
    an unrelated intervening item disrupts priming, and
    the effect is semantic, not passage of time (Deacon
    et al. 2004, intervening-item paradigm; Masson 1988).
    A two-word continuer and a forty-word turn between
    prime and offer decay the prime very differently, yet
    both priced d=2. Effective distance is
    d_eff = d + intervening_words/20, capped at d+1 so
    interference never crosses the next integer's price,
    multiplier 1 - 0.5**d_eff; intervening words are the
    word occurrences in turns strictly between the prime
    turn and the offer. d=1 has no intervening turn and
    is recency exactly; short filler prices near recency,
    long filler up to one step weaker. Entries report
    ``bank_probe_repair_offer_prime_interference``
    ({token: intervening words}) beside the distances;
    lookup only, never a new discount past the cap.
    Soft-bank ageing (``soft_bank_decay``, default on): proof
    and freshness are different doubts, so both are priced.
    A soft tail restored near the edge of the return window
    is weaker evidence than the same tail restored at once,
    so its stored ratio decays linearly toward the re-anchor
    floor (``reanchor_prompt_ratio``) as its age approaches
    ``speaker_return_max_gap_s`` -- at age 0 the stored ratio,
    at the window edge the floor, never below it and never
    a cliff to a total reset inside the window. The same
    decay prices soft-slot admission above, so one dial
    governs both; with decay off, admission compares stored
    ratios exactly as before ageing existed. A solid bank
    does not decay: its label was proof, and the return
    window already bounds its freshness. Entries report
    ``bank_soft_restore`` / ``bank_ratio`` (effective, after
    ageing) / ``bank_stored_ratio`` / ``bank_age_s`` and
    ``boundary_soft`` / ``soft_previous`` / ``fragility_ratio``
    (the incoming turn's cap ratio, 1.0 when solid or
    unmeasured). Setting ``boundary_solid_s`` equal to
    ``boundary_fragility_s`` disables the soft band.

    ``history`` is ordered dicts with ``start``/``end`` seconds
    and ``text``, plus optional ``continued``, ``decision`` and
    ``loop`` (auto-detected from the text when absent). Returns
    one entry per history item: the context that item should
    have received from its predecessor. Pure and deterministic;
    it never edits a transcript, it only decides what the next
    decode may be primed with.
    """
    if max_gap_s < 0:
        raise ValueError("max_gap_s must be >= 0")
    if max_prompt_chars < 1:
        raise ValueError("max_prompt_chars must be >= 1")
    if speaker_return_max_gap_s < 0:
        raise ValueError("speaker_return_max_gap_s must be >= 0")
    if not 0 <= overlap_tolerance <= 1:
        raise ValueError("overlap_tolerance must be within [0, 1]")
    if reanchor_window_s < 0 or reanchor_max_duration_s < 0:
        raise ValueError("reanchor window/duration must be >= 0")
    if not 0 < reanchor_prompt_ratio <= 1:
        raise ValueError("reanchor_prompt_ratio must be in (0, 1]")
    if boundary_fragility_s < 0:
        raise ValueError("boundary_fragility_s must be >= 0")
    if not isinstance(soft_bank_decay, bool):
        raise ValueError("soft_bank_decay must be a bool")
    if (isinstance(soft_admission_margin, bool)
            or not isinstance(soft_admission_margin,
                              (int, float))
            or not 0 <= soft_admission_margin <= 0.5):
        raise ValueError(
            "soft_admission_margin must be within [0, 0.5]")
    if (isinstance(soft_flap_penalty, bool)
            or not isinstance(soft_flap_penalty, (int, float))
            or not 0 <= soft_flap_penalty <= 0.25):
        raise ValueError(
            "soft_flap_penalty must be within [0, 0.25]")
    if (isinstance(soft_tenure_hangover_s, bool)
            or not isinstance(soft_tenure_hangover_s,
                              (int, float))
            or not 0 <= soft_tenure_hangover_s <= 60):
        raise ValueError(
            "soft_tenure_hangover_s must be within [0, 60]")
    if (soft_tenure_hangover_s > 0
            and soft_admission_margin == 0
            and soft_flap_penalty == 0):
        raise ValueError(
            "soft_tenure_hangover_s needs soft_admission_"
            "margin or soft_flap_penalty above 0")
    if not isinstance(soft_reuse_split, bool):
        raise ValueError("soft_reuse_split must be a bool")
    if soft_reuse_split and soft_flap_penalty == 0:
        raise ValueError(
            "soft_reuse_split needs soft_flap_penalty "
            "above 0")
    if not isinstance(soft_challenger_probation, bool):
        raise ValueError(
            "soft_challenger_probation must be a bool")
    if (soft_challenger_probation
            and soft_tenure_hangover_s == 0):
        raise ValueError(
            "soft_challenger_probation needs "
            "soft_tenure_hangover_s above 0")
    if not isinstance(soft_ticket_decay, bool):
        raise ValueError("soft_ticket_decay must be a bool")
    if soft_ticket_decay and not soft_challenger_probation:
        raise ValueError(
            "soft_ticket_decay needs "
            "soft_challenger_probation")
    if not isinstance(soft_probe_credit, bool):
        raise ValueError("soft_probe_credit must be a bool")
    if soft_probe_credit and not soft_reuse_split:
        raise ValueError(
            "soft_probe_credit needs soft_reuse_split")
    if not isinstance(soft_flap_one_cut, bool):
        raise ValueError("soft_flap_one_cut must be a bool")
    if soft_flap_one_cut and soft_flap_penalty == 0:
        raise ValueError(
            "soft_flap_one_cut needs soft_flap_penalty "
            "above 0")
    if not isinstance(soft_single_clock_waiver, bool):
        raise ValueError(
            "soft_single_clock_waiver must be a bool")
    if soft_single_clock_waiver and not soft_ticket_decay:
        raise ValueError(
            "soft_single_clock_waiver needs "
            "soft_ticket_decay")
    if not isinstance(soft_flap_two_arming, bool):
        raise ValueError("soft_flap_two_arming must be a bool")
    if soft_flap_two_arming and soft_flap_penalty == 0:
        raise ValueError(
            "soft_flap_two_arming needs soft_flap_penalty "
            "above 0")
    if not isinstance(soft_flap_keep_priced, bool):
        raise ValueError(
            "soft_flap_keep_priced must be a bool")
    if soft_flap_keep_priced and soft_flap_penalty == 0:
        raise ValueError(
            "soft_flap_keep_priced needs soft_flap_penalty "
            "above 0")
    if not isinstance(soft_flap_two_half_life, bool):
        raise ValueError(
            "soft_flap_two_half_life must be a bool")
    if soft_flap_two_half_life and soft_flap_penalty == 0:
        raise ValueError(
            "soft_flap_two_half_life needs "
            "soft_flap_penalty above 0")
    if not isinstance(soft_flap_cause_tagged, bool):
        raise ValueError(
            "soft_flap_cause_tagged must be a bool")
    if soft_flap_cause_tagged and soft_flap_penalty == 0:
        raise ValueError(
            "soft_flap_cause_tagged needs "
            "soft_flap_penalty above 0")
    if not isinstance(soft_probe_workload, bool):
        raise ValueError(
            "soft_probe_workload must be a bool")
    if soft_probe_workload and not soft_probe_credit:
        raise ValueError(
            "soft_probe_workload needs "
            "soft_probe_credit")
    if not isinstance(soft_probe_cumulative, bool):
        raise ValueError(
            "soft_probe_cumulative must be a bool")
    if soft_probe_cumulative and not soft_probe_workload:
        raise ValueError(
            "soft_probe_cumulative needs "
            "soft_probe_workload")
    if (isinstance(soft_probe_allowance, bool)
            or not isinstance(soft_probe_allowance,
                              (int, float))):
        raise ValueError(
            "soft_probe_allowance must be a number")
    if not 0.0 <= soft_probe_allowance < 0.25:
        raise ValueError(
            "soft_probe_allowance must be in [0, 0.25)")
    if soft_probe_allowance and not soft_probe_cumulative:
        raise ValueError(
            "soft_probe_allowance needs "
            "soft_probe_cumulative")
    if not isinstance(soft_probe_drain, bool):
        raise ValueError(
            "soft_probe_drain must be a bool")
    if soft_probe_drain and not soft_probe_allowance:
        raise ValueError(
            "soft_probe_drain needs "
            "soft_probe_allowance above 0")
    if not isinstance(soft_probe_escrow, bool):
        raise ValueError(
            "soft_probe_escrow must be a bool")
    if soft_probe_escrow and not soft_probe_drain:
        raise ValueError(
            "soft_probe_escrow needs "
            "soft_probe_drain")
    if not isinstance(soft_probe_escrow_content_gate,
                      bool):
        raise ValueError(
            "soft_probe_escrow_content_gate "
            "must be a bool")
    if (soft_probe_escrow_content_gate
            and not soft_probe_escrow):
        raise ValueError(
            "soft_probe_escrow_content_gate needs "
            "soft_probe_escrow")
    if not isinstance(soft_probe_correction_charge,
                      bool):
        raise ValueError(
            "soft_probe_correction_charge must be a bool")
    if (soft_probe_correction_charge
            and not soft_probe_escrow_content_gate):
        raise ValueError(
            "soft_probe_correction_charge needs "
            "soft_probe_escrow_content_gate")
    if not isinstance(soft_probe_repair_grading, bool):
        raise ValueError(
            "soft_probe_repair_grading must be a bool")
    if (soft_probe_repair_grading
            and not soft_probe_correction_charge):
        raise ValueError(
            "soft_probe_repair_grading needs "
            "soft_probe_correction_charge")
    if not isinstance(soft_probe_repair_escalation,
                      bool):
        raise ValueError(
            "soft_probe_repair_escalation must be a bool")
    if (soft_probe_repair_escalation
            and not soft_probe_repair_grading):
        raise ValueError(
            "soft_probe_repair_escalation needs "
            "soft_probe_repair_grading")
    if not isinstance(soft_probe_repair_trajectory, bool):
        raise ValueError(
            "soft_probe_repair_trajectory must be a bool")
    if (soft_probe_repair_trajectory
            and not soft_probe_repair_escalation):
        raise ValueError(
            "soft_probe_repair_trajectory needs "
            "soft_probe_repair_escalation")
    if not isinstance(soft_probe_repair_offer, bool):
        raise ValueError(
            "soft_probe_repair_offer must be a bool")
    if (soft_probe_repair_offer
            and not soft_probe_repair_trajectory):
        raise ValueError(
            "soft_probe_repair_offer needs "
            "soft_probe_repair_trajectory")
    if not isinstance(soft_probe_repair_offer_overlap,
                      bool):
        raise ValueError(
            "soft_probe_repair_offer_overlap must be "
            "a bool")
    if (soft_probe_repair_offer_overlap
            and not soft_probe_repair_offer):
        raise ValueError(
            "soft_probe_repair_offer_overlap needs "
            "soft_probe_repair_offer")
    if not isinstance(
            soft_probe_repair_offer_overlap_rarity, bool):
        raise ValueError(
            "soft_probe_repair_offer_overlap_rarity must "
            "be a bool")
    if (soft_probe_repair_offer_overlap_rarity
            and not soft_probe_repair_offer_overlap):
        raise ValueError(
            "soft_probe_repair_offer_overlap_rarity needs "
            "soft_probe_repair_offer_overlap")
    if not isinstance(
            soft_probe_repair_offer_overlap_priming, bool):
        raise ValueError(
            "soft_probe_repair_offer_overlap_priming must "
            "be a bool")
    if (soft_probe_repair_offer_overlap_priming
            and not soft_probe_repair_offer_overlap_rarity):
        raise ValueError(
            "soft_probe_repair_offer_overlap_priming needs "
            "soft_probe_repair_offer_overlap_rarity")
    if not isinstance(
            soft_probe_repair_offer_overlap_prime_recency,
            bool):
        raise ValueError(
            "soft_probe_repair_offer_overlap_prime_"
            "recency must be a bool")
    if (soft_probe_repair_offer_overlap_prime_recency
            and not soft_probe_repair_offer_overlap_priming):
        raise ValueError(
            "soft_probe_repair_offer_overlap_prime_"
            "recency needs "
            "soft_probe_repair_offer_overlap_priming")
    if not isinstance(
            soft_probe_repair_offer_overlap_prime_interference,
            bool):
        raise ValueError(
            "soft_probe_repair_offer_overlap_prime_"
            "interference must be a bool")
    if (soft_probe_repair_offer_overlap_prime_interference
            and not soft_probe_repair_offer_overlap_prime_recency):
        raise ValueError(
            "soft_probe_repair_offer_overlap_prime_"
            "interference needs "
            "soft_probe_repair_offer_overlap_prime_recency")
    if boundary_solid_s < boundary_fragility_s:
        raise ValueError(
            "boundary_solid_s must be >= boundary_fragility_s")
    plan = []
    prev = None
    reanchoring = False
    fragile = False
    soft = False

    def _fragile(it):
        flip = it.get("boundary_flip_s")
        return flip is not None and float(flip) <= boundary_fragility_s

    def _soft(it):
        flip = it.get("boundary_flip_s")
        return (flip is not None
                and boundary_fragility_s < float(flip)
                < boundary_solid_s)

    def _ratio(it):
        # Cap ratio from flip distance: floor at/below the
        # fragile edge, linear through the soft band, full
        # at/above solid or when unmeasured.
        flip = it.get("boundary_flip_s")
        if flip is None or float(flip) >= boundary_solid_s:
            return 1.0
        if float(flip) <= boundary_fragility_s:
            return reanchor_prompt_ratio
        frac = ((float(flip) - boundary_fragility_s)
                / (boundary_solid_s - boundary_fragility_s))
        return reanchor_prompt_ratio + frac * (
            1.0 - reanchor_prompt_ratio)
    def _aged_ratio(stored, age_s):
        # Effective soft ratio after ageing: stored at age 0,
        # re-anchor floor at the return-window edge, linear
        # between, never below the floor. Decay off (or a
        # zero window) returns the stored ratio unchanged.
        if not soft_bank_decay or speaker_return_max_gap_s <= 0:
            return stored
        frac = min(1.0, max(0.0, age_s
                            / speaker_return_max_gap_s))
        return (reanchor_prompt_ratio
                + (stored - reanchor_prompt_ratio)
                * (1.0 - frac))

    def _flap_exponent(spk, st, since, at):
        # Ordinary-component decay exponent: elapsed over
        # half-life window/2, or active/idle split under
        # two-half-life. Probe component uses half of it.
        half = speaker_return_max_gap_s / 2.0
        if not soft_flap_two_half_life or at <= since:
            return max(0.0, at - since) / half
        window = speaker_return_max_gap_s
        active = 0.0
        cur_lo = cur_hi = None
        for use in sorted(flap_uses.get(spk, ())):
            lo = max(since, use)
            hi = min(at, use + window / 4.0)
            if hi <= lo:
                continue
            if cur_lo is None:
                cur_lo, cur_hi = lo, hi
            elif lo <= cur_hi:
                cur_hi = max(cur_hi, hi)
            else:
                active += cur_hi - cur_lo
                cur_lo, cur_hi = lo, hi
        if cur_lo is not None:
            active += cur_hi - cur_lo
        idle = (at - since) - active
        return active / half + idle / window

    def _flap_components(spk, at):
        # (ordinary, probe) decayed components. Untagged
        # state is all ordinary, exactly the old score.
        st = flap.get(spk)
        if st is None:
            return 0.0, 0.0
        ordinary = st.get("ordinary", st["score"])
        probe_c = st.get("probe", 0.0)
        half = speaker_return_max_gap_s / 2.0
        if half <= 0:
            return ordinary, probe_c
        since = max(st["at"], st.get("hold_until",
                                     st["at"]))
        exp = _flap_exponent(spk, st, since, at)
        return (ordinary * (0.5 ** exp),
                probe_c * (0.5 ** (exp / 2.0)))

    def _flap_score(spk, at):
        if soft_flap_cause_tagged:
            ordinary, probe_c = _flap_components(spk, at)
            return ordinary + probe_c
        st = flap.get(spk)
        if st is None:
            return 0.0
        half = speaker_return_max_gap_s / 2.0
        if half <= 0:
            return st["score"]
        since = max(st["at"], st.get("hold_until",
                                     st["at"]))
        return st["score"] * (0.5 ** _flap_exponent(
            spk, st, since, at))

    def _flap_store(spk, ordinary, probe_c, at):
        # Cap the sum at 0.25, scaling components
        # proportionally so the cause mix survives.
        total = ordinary + probe_c
        if total > 0.25:
            ordinary *= 0.25 / total
            probe_c *= 0.25 / total
            total = 0.25
        flap[spk] = {
            "score": total, "at": at,
            "ordinary": ordinary, "probe": probe_c,
            "hold_until": at + (
                speaker_return_max_gap_s / 4.0
                if soft_flap_keep_priced else 0.0)}
        return total

    bank = {}  # speaker -> {text, end, index} last trusted turn
    soft_bank = {}  # speaker -> same + ratio, soft turns only
    flap = {}  # speaker -> {score, at} route-flap damping state
    pending = {}  # speaker -> (start, tenure extra at issue)
    probe = set()  # speakers on a half-open probe
    probe_receipts = {}  # speaker -> (decayed sum, at)
    probe_repair_streak = {}  # speaker -> consecutive
    # graded repair initiators in the open probe
    probe_repair_last_grade = {}  # speaker -> last
    # graded initiator, for trajectory slope
    probe_repair_offer = {}  # speaker -> {base, held,
    # tokens} restricted-offer escrow awaiting uptake
    probe_escrow = {}  # speaker -> (drained held, at)
    reopened = set()  # probe failed: next restore demotes
    flap_charged = {}  # speaker -> charge time, this round
    flap_pending = {}  # speaker -> first (free) flip time
    flap_uses = {}  # speaker -> [soft-restore start times]
    for index, item in enumerate(history):
        start, end = float(item["start"]), float(item["end"])
        if end < start:
            raise ValueError("history item end before start")
        if prev is None:
            plan.append({"index": index, "carry": False,
                         "prompt": None, "gap_s": None,
                         "reason": "stream_start",
                         "prompt_truncated": False,
                         "source_index": None,
                         "speaker_change": False,
                         "prompt_digits_masked": 0,
                         "prompt_digit_classes": [],
                         "overlap_previous": False,
                         "overlap_incoming":
                             _is_overlapped(item,
                                            overlap_tolerance),
                         "post_overlap_reanchor": False,
                         "reanchor_previous": False,
                         "boundary_fragile": _fragile(item),
                         "fragile_previous": False,
                         "boundary_soft": _soft(item),
                         "soft_previous": False,
                         "fragility_ratio": round(
                             _ratio(item)
                             if item.get("speaker") is not None
                             else 1.0, 3),
                         "bank_soft_restore": False,
                         "bank_reuse_demoted": False,
                         "bank_probe_started": False,
                         "bank_probe_workload": None,
                         "bank_probe_credit": None,
                         "bank_probe_receipts": None,
                         "bank_probe_receipt_added": None,
                         "bank_probe_receipt_drained": None,
                         "bank_probe_escrow": None,
                         "bank_probe_escrow_returned": None,
                         "bank_probe_escrow_forfeited": None,
                         "bank_probe_escrow_gate": None,
                         "bank_probe_correction_charge":
                             None,
                         "bank_probe_repair_grade": None,
                         "bank_probe_repair_streak": None,
                         "bank_probe_repair_multiplier":
                             None,
                         "bank_probe_repair_slope": None,
                         "bank_probe_repair_offer_escrow":
                             None,
                         "bank_probe_repair_offer_settlement":
                             None,
                         "bank_probe_repair_offer_settled":
                             None,
                         "bank_probe_repair_offer_overlap":
                             None,
                         "bank_probe_repair_offer_overlap_weighted":
                             None,
                         "bank_probe_repair_offer_primed":
                             None,
                         "bank_probe_repair_offer_prime_distances":
                             None,
                         "bank_probe_repair_offer_prime_interference":
                             None,
                         "bank_ratio": 1.0,
                         "bank_stored_ratio": 1.0,
                         "bank_age_s": None,
                         "prompt_cap_chars": max_prompt_chars})
        else:
            gap = round(max(0.0, start - prev["end"]), 3)
            text = str(prev.get("text") or "").strip()
            loop = prev.get("loop")
            if loop is None:
                loop = repetition_report(text)["loop"]
            cur_spk = item.get("speaker")
            prev_spk = prev.get("speaker")
            speaker_change = (cur_spk is not None
                              and prev_spk is not None
                              and cur_spk != prev_spk)
            source_index = index - 1
            seed = text
            bank_ratio = 1.0
            bank_stored_ratio = 1.0
            bank_age_s = None
            bank_reuse_demoted = False
            bank_probe_started = False
            overlap_prev = _is_overlapped(prev, overlap_tolerance)
            overlap_cur = _is_overlapped(item, overlap_tolerance)
            reanchoring = (overlap_prev and not overlap_cur
                           and gap <= reanchor_window_s
                           and end - start
                           <= reanchor_max_duration_s)
            reanchor_prev = bool(prev.get("_reanchoring"))
            fragile = _fragile(item)
            fragile_prev = bool(prev.get("_fragile"))
            soft = _soft(item)
            soft_prev = bool(prev.get("_soft"))
            if overlap_cur:
                # Two voices arriving: no prompt may prime a
                # blended decode, not even the speaker's own
                # banked tail or a continued sentence.
                carry, reason = False, "overlap_incoming"
            elif (text and not loop and not overlap_prev
                    and prev.get("continued")):
                carry, reason = True, "continued_utterance"
            elif fragile and cur_spk is not None:
                # A tiny boundary shift hands this labelled
                # turn to the other speaker: no speaker-specific
                # seed may prime it -- neither a banked restore
                # nor the previous speaker's tail. Unlabelled
                # chronological carry is unaffected (no identity
                # is being asserted), as is a continued segment
                # above (same utterance, label is noise).
                carry, reason = False, "boundary_fragile"
            elif speaker_change:
                # The seed would be the incoming speaker's own
                # banked tail, so the previous speaker's loop /
                # empty / untrusted turn cannot poison it and
                # must not block the restore either.
                banked = bank.get(cur_spk)
                soft_banked = soft_bank.get(cur_spk)
                if reanchoring:
                    # Label not yet proof of identity: never
                    # restore one speaker's tail onto a short
                    # post-overlap turn that may be the other.
                    carry, reason = False, "post_overlap_reanchor"
                elif (banked is not None and start - banked["end"]
                        <= speaker_return_max_gap_s):
                    carry, reason = True, "speaker_return_restore"
                    seed = banked["text"]
                    source_index = banked["index"]
                    bank_age_s = round(start - banked["end"], 3)
                elif (soft_banked is not None
                        and start - soft_banked["end"]
                        <= speaker_return_max_gap_s):
                    # No fresh solid tail: restore the soft
                    # tail at its stored ratio aged toward
                    # the floor, never full, never a cliff.
                    carry, reason = True, "speaker_return_restore"
                    seed = soft_banked["text"]
                    source_index = soft_banked["index"]
                    bank_stored_ratio = soft_banked["ratio"]
                    bank_age_s = round(
                        start - soft_banked["end"], 3)
                    bank_ratio = _aged_ratio(
                        bank_stored_ratio, bank_age_s)
                    if soft_flap_two_half_life:
                        # The slot seeded a return: this
                        # stretch is observed stability.
                        flap_uses.setdefault(
                            cur_spk, []).append(start)
                    if soft_reuse_split:
                        reuse_bar = (
                            reanchor_prompt_ratio
                            + _flap_score(cur_spk, start)
                            / 2.0)
                        if (bank_ratio < reuse_bar
                                or (soft_probe_credit
                                    and cur_spk in reopened)):
                            # Churned slot (or a re-opened
                            # breaker): restore, but prime
                            # at the floor cap only.
                            bank_ratio = reanchor_prompt_ratio
                            bank_reuse_demoted = True
                            if soft_probe_credit:
                                # The demoted restore is a
                                # half-open probe.
                                reopened.discard(cur_spk)
                                probe.add(cur_spk)
                                bank_probe_started = True
                elif banked is not None or soft_banked is not None:
                    carry, reason = False, "speaker_return_stale"
                else:
                    carry, reason = False, "speaker_change"
            elif overlap_prev:
                # Reached only when the seed would be the
                # overlapped turn itself; a speaker-return
                # restore above seeds from the clean bank.
                carry, reason = False, "overlap_previous"
            elif not text:
                carry, reason = False, "empty_previous"
            elif loop:
                carry, reason = False, "loop_poison"
            elif (cur_spk is None) != (prev_spk is None):
                carry, reason = False, "speaker_unknown"
            elif gap > max_gap_s:
                carry, reason = False, "long_pause"
            elif prev.get("decision") not in (None, "accept"):
                carry, reason = False, "untrusted_previous"
            else:
                carry, reason = True, "short_pause_trusted"
            prompt, truncated = None, False
            ratio = 1.0
            if reanchor_prev or fragile_prev:
                ratio = min(ratio, reanchor_prompt_ratio)
            if soft_prev and reason == "short_pause_trusted":
                # Seed is the soft turn's own tail: scale by
                # how far its boundary was from flipping it.
                ratio = min(ratio, _ratio(prev))
            if bank_ratio < 1.0:
                ratio = min(ratio, bank_ratio)
            if (soft and cur_spk is not None
                    and reason != "continued_utterance"):
                # Priming a probably-right label: scale by
                # the incoming turn's own flip distance.
                ratio = min(ratio, _ratio(item))
            cap = max(1, int(max_prompt_chars * ratio))
            digits_masked, digit_classes = 0, []
            if carry:
                prompt = seed
                if mask_prompt_digits and reason != "continued_utterance":
                    census = prompt_digit_census(prompt)
                    prompt = census["masked_text"]
                    digits_masked = census["masked_digits"]
                    digit_classes = census["classes"]
                if len(prompt) > cap:
                    cut = prompt[-cap:]
                    prompt = cut.split(" ", 1)[-1].strip() or cut
                    truncated = True
            plan.append({"index": index, "carry": carry,
                         "prompt": prompt, "gap_s": gap,
                         "reason": reason,
                         "prompt_truncated": truncated,
                         "source_index": (source_index if carry
                                          else None),
                         "speaker_change": speaker_change,
                         "prompt_digits_masked": digits_masked,
                         "prompt_digit_classes": digit_classes,
                         "overlap_previous": overlap_prev,
                         "overlap_incoming": overlap_cur,
                         "post_overlap_reanchor": reanchoring,
                         "reanchor_previous": reanchor_prev,
                         "boundary_fragile": fragile,
                         "fragile_previous": fragile_prev,
                         "boundary_soft": soft,
                         "soft_previous": soft_prev,
                         "fragility_ratio": round(
                             _ratio(item)
                             if cur_spk is not None else 1.0, 3),
                         "bank_soft_restore": bank_ratio < 1.0,
                         "bank_reuse_demoted":
                             bank_reuse_demoted,
                         "bank_probe_started":
                             bank_probe_started,
                         "bank_probe_workload": None,
                         "bank_probe_credit": None,
                         "bank_probe_receipts": None,
                         "bank_probe_receipt_added": None,
                         "bank_probe_receipt_drained": None,
                         "bank_probe_escrow": None,
                         "bank_probe_escrow_returned": None,
                         "bank_probe_escrow_forfeited": None,
                         "bank_probe_escrow_gate": None,
                         "bank_probe_correction_charge":
                             None,
                         "bank_probe_repair_grade": None,
                         "bank_probe_repair_streak": None,
                         "bank_probe_repair_multiplier":
                             None,
                         "bank_probe_repair_slope": None,
                         "bank_probe_repair_offer_escrow":
                             None,
                         "bank_probe_repair_offer_settlement":
                             None,
                         "bank_probe_repair_offer_settled":
                             None,
                         "bank_probe_repair_offer_overlap":
                             None,
                         "bank_probe_repair_offer_overlap_weighted":
                             None,
                         "bank_probe_repair_offer_primed":
                             None,
                         "bank_probe_repair_offer_prime_distances":
                             None,
                         "bank_probe_repair_offer_prime_interference":
                             None,
                         "bank_ratio": round(bank_ratio, 3),
                         "bank_stored_ratio": round(
                             bank_stored_ratio, 3),
                         "bank_age_s": bank_age_s,
                         "prompt_cap_chars": cap})
        # Bank maintenance for THIS item: only a trusted,
        # non-looped, non-empty labelled turn may be restored
        # when its speaker returns; anything else evicts.
        spk = item.get("speaker")
        if prev is None:
            fragile = _fragile(item)
            soft = _soft(item)
        if spk is not None and soft and not (
                reanchoring or fragile or _is_overlapped(
                    item, overlap_tolerance)):
            # Soft slot only: never touches the solid bank,
            # and proof-monotone against the incumbent's
            # AGED ratio -- a softer turn does not downgrade
            # a better-proved tail while that proof is fresh,
            # but a fresher tail wins once ageing has priced
            # the incumbent below it (ties admit: fresher).
            own = str(item.get("text") or "").strip()
            own_loop = item.get("loop")
            if own_loop is None and own:
                own_loop = repetition_report(own)["loop"]
            if (own and not own_loop
                    and item.get("decision") in (None, "accept")):
                ratio = _ratio(item)
                prior = soft_bank.get(spk)
                if prior is None:
                    admit = True
                else:
                    age = start - prior["end"]
                    if speaker_return_max_gap_s > 0:
                        margin_eff = soft_admission_margin * max(
                            0.0, 1.0 - age
                            / speaker_return_max_gap_s)
                    else:
                        margin_eff = 0.0
                    if soft_flap_penalty > 0:
                        margin_eff += _flap_score(spk, start)
                    plain_bar = _aged_ratio(
                        prior["ratio"], age) + margin_eff
                    tenure_extra = 0.0
                    if (soft_tenure_hangover_s > 0
                            and age < soft_tenure_hangover_s):
                        # Tenure hangover: a newborn incumbent
                        # demands a clear win; the extra bar
                        # fades to zero as tenure is served.
                        tenure_extra = margin_eff * max(
                            0.0, 1.0 - age
                            / soft_tenure_hangover_s)
                        margin_eff += tenure_extra
                    admit = ratio >= _aged_ratio(
                        prior["ratio"], age) + margin_eff
                    if soft_challenger_probation:
                        if admit:
                            pending.pop(spk, None)
                        elif ratio >= plain_bar:
                            if spk in pending:
                                if soft_ticket_decay:
                                    # Waiver strength decays
                                    # half-life hangover/2
                                    # from the earning turn;
                                    # a late second reference
                                    # must win almost
                                    # outright. Ticket keeps
                                    # its original timestamp.
                                    half = (
                                        soft_tenure_hangover_s
                                        / 2.0)
                                    strength = 0.5 ** (
                                        max(0.0, start
                                            - pending[spk][0])
                                        / half)
                                    charge = tenure_extra * (
                                        1.0 - strength)
                                    if soft_single_clock_waiver:
                                        # Relief budget: cap
                                        # combined relief at
                                        # either clock alone
                                        # -- bar charge is
                                        # min(extra now,
                                        # extra at issue *
                                        # (1-strength)).
                                        charge = min(
                                            tenure_extra,
                                            pending[spk][1] * (
                                                1.0 - strength))
                                    if ratio >= plain_bar + \
                                            charge:
                                        admit = True
                                        pending.pop(spk, None)
                                else:
                                    # Second reference:
                                    # promote past the
                                    # tenure extra.
                                    admit = True
                                    pending.pop(spk, None)
                            else:
                                pending[spk] = (
                                    start, tenure_extra)
                        else:
                            pending.pop(spk, None)
                if admit:
                    charged_at = flap_charged.get(spk)
                    round_open = (
                        soft_flap_one_cut
                        and charged_at is not None
                        and start - charged_at
                        <= speaker_return_max_gap_s)
                    pending_at = flap_pending.get(spk)
                    arming_free = (
                        soft_flap_two_arming
                        and not (pending_at is not None
                                 and start - pending_at
                                 <= speaker_return_max_gap_s))
                    if (prior is not None
                            and soft_flap_penalty > 0
                            and not round_open
                            and arming_free):
                        # First flip in the round: free,
                        # only arms the pending mark.
                        flap_pending[spk] = start
                    if (prior is not None
                            and soft_flap_penalty > 0
                            and not round_open
                            and not arming_free):
                        if soft_flap_cause_tagged:
                            ordinary, probe_c = \
                                _flap_components(
                                    spk, start)
                            _flap_store(
                                spk,
                                ordinary
                                + soft_flap_penalty,
                                probe_c, start)
                        else:
                            score = min(
                                0.25,
                                _flap_score(spk, start)
                                + soft_flap_penalty)
                            flap[spk] = {
                                "score": score,
                                "at": start,
                                "hold_until": start + (
                                    speaker_return_max_gap_s
                                    / 4.0
                                    if soft_flap_keep_priced
                                    else 0.0)}
                        flap_pending.pop(spk, None)
                        if soft_flap_one_cut:
                            flap_charged[spk] = start
                    if (soft_probe_credit and prior is not None
                            and spk in probe):
                        # Probe flipped the slot again:
                        # re-open -- score to cap, next
                        # restore demotes regardless.
                        probe.discard(spk)
                        probe_receipts.pop(spk, None)
                        probe_repair_streak.pop(spk, None)
                        probe_repair_last_grade.pop(spk, None)
                        probe_repair_offer.pop(spk, None)
                        probe_escrow.pop(spk, None)
                        reopened.add(spk)
                        flap_pending.pop(spk, None)
                        if soft_flap_cause_tagged:
                            # Fill to the cap into the
                            # probe component: the proved
                            # offence is what remains.
                            ordinary, probe_c = \
                                _flap_components(
                                    spk, start)
                            _flap_store(
                                spk, ordinary,
                                probe_c + max(
                                    0.0, 0.25 - ordinary
                                    - probe_c),
                                start)
                        else:
                            flap[spk] = {
                                "score": 0.25,
                                "at": start,
                                "hold_until": start + (
                                    speaker_return_max_gap_s
                                    / 4.0
                                    if soft_flap_keep_priced
                                    else 0.0)}
                    soft_bank[spk] = {"text": own, "end": end,
                                      "index": index,
                                      "ratio": ratio}
                    for other in list(flap_charged):
                        if other != spk:
                            flap_charged.pop(other, None)
                    for other in list(flap_pending):
                        if other != spk:
                            flap_pending.pop(other, None)
        elif spk is not None and (reanchoring or fragile or soft
                                or _is_overlapped(
                item, overlap_tolerance)):
            # Blended turn: never banked, but it is not this
            # speaker's poison either -- their earlier clean
            # banked tail stays, guarded by its age.
            pass
        elif spk is not None:
            own = str(item.get("text") or "").strip()
            own_loop = item.get("loop")
            if own_loop is None and own:
                own_loop = repetition_report(own)["loop"]
            if (own and not own_loop
                    and item.get("decision") in (None, "accept")):
                bank[spk] = {"text": own, "end": end,
                             "index": index}
                soft_bank.pop(spk, None)
                for other in list(flap_charged):
                    flap_charged.pop(other, None)
                for other in list(flap_pending):
                    flap_pending.pop(other, None)
                correction_charge = 0.0
                if soft_probe_credit and spk in probe:
                    # Probe success: recovery earned --
                    # halve the decayed score and keep
                    # the remainder, not amnesty.
                    credit = 1.0
                    if soft_probe_workload:
                        # Workload-validated: credit
                        # scales with exercised duration;
                        # below quarter workload, no
                        # credit and the probe stays open
                        # for a workload-bearing turn.
                        if reanchor_max_duration_s > 0:
                            workload = min(
                                1.0, (end - start)
                                / reanchor_max_duration_s)
                        else:
                            workload = 1.0
                        credit = (workload
                                  if workload >= 0.25
                                  else 0.0)
                        if soft_probe_cumulative:
                            prior_sum, prior_at = \
                                probe_receipts.get(
                                    spk, (0.0, start))
                            half = \
                                speaker_return_max_gap_s \
                                / 2.0
                            decayed = (
                                prior_sum * (0.5 ** (
                                    max(0.0, start
                                        - prior_at)
                                    / half))
                                if half > 0 else 0.0)
                            if soft_probe_drain:
                                added = ((workload
                                    - soft_probe_allowance)
                                    / (1.0
                                       - soft_probe_allowance))
                            else:
                                added = (max(
                                    0.0, workload
                                    - soft_probe_allowance)
                                    / (1.0
                                       - soft_probe_allowance))
                            escrow_returned = 0.0
                            escrow_forfeited = 0.0
                            if soft_probe_escrow:
                                held, held_at = \
                                    probe_escrow.pop(
                                        spk, (0.0, start))
                                if held > 0:
                                    held = (
                                        held * (0.5 ** (
                                            max(0.0, start
                                                - held_at)
                                            / half))
                                        if half > 0
                                        else 0.0)
                                    if workload > \
                                            soft_probe_allowance:
                                        escrow_returned = held
                                    else:
                                        escrow_forfeited = held
                            total = max(
                                0.0, decayed
                                + escrow_returned + added)
                            drained = max(
                                0.0, decayed
                                + escrow_returned - total)
                            credit = (min(1.0, total)
                                      if total >= 0.25
                                      else 0.0)
                            escrow_gate = None
                            if credit > 0:
                                probe_receipts.pop(
                                    spk, None)
                                probe_escrow.pop(
                                    spk, None)
                            else:
                                probe_receipts[spk] = (
                                    total, start)
                                if (soft_probe_escrow
                                        and drained > 0):
                                    held_amt = drained
                                    if soft_probe_escrow_content_gate:
                                        escrow_gate = \
                                            _escrow_gate(own)
                                        if escrow_gate == \
                                                "correction":
                                            held_amt = 0.0
                                        elif escrow_gate == \
                                                "filler":
                                            held_amt = \
                                                drained / 2.0
                                        elif (
                                            soft_probe_repair_grading
                                            and _repair_grade(own)
                                            in ("open",
                                                "category")):
                                            held_amt = \
                                                drained / 2.0
                                    if held_amt > 0:
                                        probe_escrow[spk] = (
                                            held_amt, start)
                            if (soft_probe_repair_escalation
                                    and workload
                                    > soft_probe_allowance):
                                # Genuine workload-bearing
                                # turn: trouble addressed,
                                # streak resets. A
                                # continuer (workload at or
                                # under allowance, no grade)
                                # neither resets nor
                                # escalates.
                                probe_repair_streak.pop(
                                    spk, None)
                                probe_repair_last_grade.pop(
                                    spk, None)
                            repair_grade = (
                                _repair_grade(own)
                                if soft_probe_repair_grading
                                else ("correction"
                                      if _escrow_gate(own)
                                      == "correction"
                                      else None))
                            offer_tokens = (
                                _repair_offer(own)
                                if soft_probe_repair_offer
                                else None)
                            offer_collect_base = 0.0
                            if soft_probe_repair_offer:
                                pending_offer = \
                                    probe_repair_offer.get(spk)
                                if pending_offer is not None:
                                    if (workload
                                            > soft_probe_allowance):
                                        # Uptake turn:
                                        # exact-token overlap
                                        # with the candidate
                                        # confirms the guess;
                                        # no overlap is no
                                        # evidence -- expire
                                        # uncharged, never
                                        # bill silence.
                                        probe_repair_offer.pop(
                                            spk, None)
                                        cand = pending_offer["tokens"]
                                        overlap = (
                                            len(cand & _tokens(own))
                                            / len(cand) if cand else 0.0)
                                        weighted = overlap
                                        primed = []
                                        prime_distances = {}
                                        prime_interference = {}
                                        if (soft_probe_repair_offer_overlap_rarity
                                                and cand):
                                            counts = {}
                                            for prior in history[:index]:
                                                for tok in str(
                                                        prior.get("text")
                                                        or "").lower().split():
                                                    tok = tok.strip(
                                                        ".,!?;:\"'()[]")
                                                    if tok in cand:
                                                        counts[tok] = (
                                                            counts.get(tok, 0)
                                                            + 1)
                                            raw = {t: 1.0 / (1.0 + counts.get(t, 0))
                                                   for t in cand}
                                            if soft_probe_repair_offer_overlap_priming:
                                                if soft_probe_repair_offer_overlap_prime_recency:
                                                    prime_distances = {
                                                        t: d for t, d in
                                                        pending_offer.get(
                                                            "prime_distances",
                                                            {}).items()
                                                        if t in cand}
                                                    primed = sorted(
                                                        prime_distances)
                                                    if soft_probe_repair_offer_overlap_prime_interference:
                                                        offer_index = pending_offer.get(
                                                            "offer_index", index)
                                                        prime_interference = {
                                                            t: sum(
                                                                len(str(history[j].get(
                                                                    "text") or "").split())
                                                                for j in range(
                                                                    offer_index - d + 1,
                                                                    offer_index)
                                                                if 0 <= j < len(history))
                                                            for t, d in
                                                            prime_distances.items()}
                                                    for t, d in \
                                                            prime_distances.items():
                                                        d_eff = d
                                                        if soft_probe_repair_offer_overlap_prime_interference:
                                                            d_eff = min(
                                                                d + 1.0,
                                                                d + prime_interference.get(t, 0) / 20.0)
                                                        raw[t] *= (
                                                            1.0
                                                            - 0.5 ** d_eff)
                                                else:
                                                    primed = sorted(
                                                        cand & pending_offer.get(
                                                            "primed", set()))
                                                    for t in primed:
                                                        raw[t] *= 0.5
                                            total_raw = sum(raw.values())
                                            capped = {
                                                t: min(w, total_raw - w)
                                                if len(cand) > 1 else w
                                                for t, w in raw.items()}
                                            denom = sum(capped.values())
                                            weighted = (
                                                sum(capped[t] for t in
                                                    cand & _tokens(own))
                                                / denom if denom else 0.0)
                                        if (soft_probe_repair_offer_overlap
                                                and 0.0 < overlap < 1.0):
                                            # Partial acceptance: forfeit
                                            # the confirmed share, collect
                                            # the unconfirmed remainder
                                            # on this turn.
                                            collected = (
                                                pending_offer["held"]
                                                * (1.0 - weighted))
                                            correction_charge += collected
                                            plan[index][
                                                "bank_probe_repair_offer_settlement"] = \
                                                "partial"
                                            plan[index][
                                                "bank_probe_repair_offer_settled"] = \
                                                round(collected, 3)
                                        else:
                                            plan[index][
                                                "bank_probe_repair_offer_settlement"] = \
                                                ("confirmed" if overlap
                                                 else "expired")
                                            plan[index][
                                                "bank_probe_repair_offer_settled"] = \
                                                round(
                                                    pending_offer["held"], 3)
                                        if soft_probe_repair_offer_overlap:
                                            plan[index][
                                                "bank_probe_repair_offer_overlap"] = \
                                                round(overlap, 3)
                                        if soft_probe_repair_offer_overlap_rarity:
                                            plan[index][
                                                "bank_probe_repair_offer_overlap_weighted"] = \
                                                round(weighted, 3)
                                        if soft_probe_repair_offer_overlap_priming:
                                            plan[index][
                                                "bank_probe_repair_offer_primed"] = \
                                                primed
                                        if soft_probe_repair_offer_overlap_prime_recency:
                                            plan[index][
                                                "bank_probe_repair_offer_prime_distances"] = \
                                                dict(sorted(
                                                    prime_distances.items()))
                                        if soft_probe_repair_offer_overlap_prime_interference:
                                            plan[index][
                                                "bank_probe_repair_offer_prime_interference"] = \
                                                dict(sorted(
                                                    prime_interference.items()))
                                    elif (repair_grade
                                            is not None
                                            or offer_tokens
                                            is not None):
                                        # Trouble survived
                                        # the guess: collect
                                        # below at this
                                        # turn's multiplier.
                                        probe_repair_offer.pop(
                                            spk, None)
                                        offer_collect_base = \
                                            pending_offer["base"]
                                if (repair_grade is None
                                        and offer_tokens
                                        is not None):
                                    repair_grade = "offer"
                            if (soft_probe_correction_charge
                                    and workload
                                    <= soft_probe_allowance
                                    and repair_grade
                                    is not None):
                                # Other-initiated repair
                                # during an open probe:
                                # charged after any
                                # halving below, so this
                                # turn's receipt cannot
                                # erase it in one step.
                                correction_charge = (
                                    0.0625 * {"open": 1 / 3,
                                              "category": 2 / 3,
                                              "correction": 1.0,
                                              "offer": 1 / 3}
                                    [repair_grade])
                                plan[index][
                                    "bank_probe_repair_grade"] = \
                                    repair_grade
                                if soft_probe_repair_escalation:
                                    streak = (
                                        probe_repair_streak.get(
                                            spk, 0) + 1)
                                    probe_repair_streak[spk] = \
                                        streak
                                    multiplier = min(
                                        2.0,
                                        1.0 + 0.5
                                        * (streak - 1))
                                    if soft_probe_repair_trajectory:
                                        rank = {
                                            "open": 0,
                                            "category": 1,
                                            "offer": 1,
                                            "correction": 2}
                                        last_grade = (
                                            probe_repair_last_grade
                                            .get(spk))
                                        slope = None
                                        if last_grade is not None:
                                            if "correction" in (
                                                    last_grade,
                                                    repair_grade):
                                                slope = "correction"
                                                multiplier = 2.0
                                            elif (rank[repair_grade]
                                                  > rank[last_grade]):
                                                slope = "rising"
                                            elif (rank[repair_grade]
                                                  < rank[last_grade]):
                                                slope = "falling"
                                                multiplier = min(
                                                    2.0,
                                                    multiplier
                                                    + 0.5)
                                            else:
                                                slope = "flat"
                                        plan[index][
                                            "bank_probe_repair_slope"] = \
                                            slope
                                    probe_repair_last_grade[spk] = \
                                        repair_grade
                                    correction_charge *= \
                                        multiplier
                                    plan[index][
                                        "bank_probe_repair_streak"] = \
                                        streak
                                    plan[index][
                                        "bank_probe_repair_multiplier"] = \
                                        multiplier
                                    if offer_collect_base:
                                        collected = (
                                            offer_collect_base
                                            * multiplier)
                                        correction_charge += \
                                            collected
                                        plan[index][
                                            "bank_probe_repair_offer_settlement"] = \
                                            "collected"
                                        plan[index][
                                            "bank_probe_repair_offer_settled"] = \
                                            round(collected, 3)
                                    if repair_grade == "offer":
                                        base = 0.0625 / 3.0
                                        held = base * multiplier
                                        probe_repair_offer[spk] = {
                                            "base": base,
                                            "held": held,
                                            "offer_index": index,
                                            "tokens":
                                                offer_tokens,
                                            "primed": (
                                                _tokens(str(
                                                    history[index - 1].get(
                                                        "text") or ""))
                                                if index > 0
                                                else set()),
                                            "prime_distances": {
                                                t: d
                                                for d in range(
                                                    1, 5)
                                                if index - d >= 0
                                                for t in _tokens(str(
                                                    history[
                                                        index - d].get(
                                                        "text")
                                                    or ""))
                                                if t not in {
                                                    u
                                                    for e in range(
                                                        1, d)
                                                    if index - e >= 0
                                                    for u in _tokens(
                                                        str(history[
                                                            index - e]
                                                            .get("text")
                                                            or ""))}}}
                                        plan[index][
                                            "bank_probe_repair_offer_escrow"] = \
                                            round(held, 3)
                            escrow_held = (
                                probe_escrow.get(
                                    spk, (0.0, start))[0]
                                if soft_probe_escrow
                                else 0.0)
                            plan[index][
                                "bank_probe_receipts"] = \
                                round(total, 3)
                            plan[index][
                                "bank_probe_receipt_added"] = \
                                round(added, 3)
                            plan[index][
                                "bank_probe_receipt_drained"] = \
                                round(drained, 3)
                            plan[index][
                                "bank_probe_escrow"] = \
                                round(escrow_held, 3)
                            plan[index][
                                "bank_probe_escrow_returned"] = \
                                round(escrow_returned, 3)
                            plan[index][
                                "bank_probe_escrow_forfeited"] = \
                                round(escrow_forfeited, 3)
                            plan[index][
                                "bank_probe_escrow_gate"] = \
                                escrow_gate
                        plan[index][
                            "bank_probe_workload"] = \
                            round(workload, 3)
                        plan[index][
                            "bank_probe_credit"] = \
                            round(credit, 3)
                    if credit > 0:
                        probe.discard(spk)
                        probe_repair_streak.pop(spk, None)
                        probe_repair_last_grade.pop(spk, None)
                        probe_repair_offer.pop(spk, None)
                        if soft_flap_cause_tagged:
                            # Halving cuts ordinary
                            # first: earned recovery
                            # forgives noise before the
                            # proved offence. Partial
                            # workload cuts ordinary
                            # only; the probe component
                            # needs a full receipt.
                            ordinary, probe_c = \
                                _flap_components(
                                    spk, start)
                            cut = ((ordinary + probe_c)
                                   / 2.0 * credit)
                            if credit < 1.0:
                                cut = min(cut, ordinary)
                            from_ordinary = min(
                                ordinary, cut)
                            ordinary -= from_ordinary
                            probe_c -= (cut
                                        - from_ordinary)
                            if ordinary + probe_c > 0:
                                flap[spk] = {
                                    "score": ordinary
                                    + probe_c,
                                    "at": start,
                                    "ordinary": ordinary,
                                    "probe": probe_c}
                            else:
                                flap.pop(spk, None)
                        else:
                            kept = _flap_score(
                                spk, start) * (
                                    1.0 - credit / 2.0)
                            if kept > 0:
                                flap[spk] = {
                                    "score": kept,
                                    "at": start}
                            else:
                                flap.pop(spk, None)
                    if correction_charge > 0:
                        ordinary, probe_c = \
                            _flap_components(spk, start)
                        before = ordinary + probe_c
                        after = _flap_store(
                            spk, ordinary,
                            probe_c + correction_charge,
                            start)
                        plan[index][
                            "bank_probe_correction_charge"] = \
                            round(after - before, 3)
                else:
                    flap.pop(spk, None)
                pending.pop(spk, None)
            else:
                bank.pop(spk, None)
                soft_bank.pop(spk, None)
                flap.pop(spk, None)
                flap_charged.pop(spk, None)
                flap_pending.pop(spk, None)
                pending.pop(spk, None)
                probe.discard(spk)
                probe_receipts.pop(spk, None)
                probe_repair_streak.pop(spk, None)
                probe_repair_last_grade.pop(spk, None)
                probe_repair_offer.pop(spk, None)
                probe_escrow.pop(spk, None)
                reopened.discard(spk)
        prev = {**item, "start": start, "end": end,
                "_reanchoring": reanchoring, "_fragile": fragile,
                "_soft": soft}
    return plan


def next_context(history, next_start, max_gap_s=1.5,
                 max_prompt_chars=200, next_speaker=None,
                 speaker_return_max_gap_s=30.0,
                 mask_prompt_digits=True, next_overlap=False,
                 overlap_tolerance=0.1, reanchor_window_s=0.8,
                 reanchor_max_duration_s=1.0,
                 reanchor_prompt_ratio=0.5,
                 next_duration_s=0.0, boundary_fragility_s=0.1,
                 boundary_solid_s=0.5, soft_bank_decay=True,
                 next_boundary_flip_s=None,
                 soft_admission_margin=0.0,
                 soft_flap_penalty=0.0,
                 soft_tenure_hangover_s=0.0,
                 soft_reuse_split=False,
                 soft_challenger_probation=False,
                 soft_probe_credit=False,
                 soft_ticket_decay=False,
                 soft_flap_one_cut=False,
                 soft_single_clock_waiver=False,
                 soft_flap_two_arming=False,
                 soft_flap_keep_priced=False,
                 soft_flap_two_half_life=False,
                 soft_flap_cause_tagged=False,
                 soft_probe_workload=False,
                 soft_probe_cumulative=False,
                 soft_probe_allowance=0.0,
                 soft_probe_drain=False,
                 soft_probe_escrow=False,
                 soft_probe_escrow_content_gate=False,
                 soft_probe_correction_charge=False,
                       soft_probe_repair_grading=False,
                 soft_probe_repair_escalation=False,
                 soft_probe_repair_trajectory=False,
                 soft_probe_repair_offer=False,
                 soft_probe_repair_offer_overlap=False,
                       soft_probe_repair_offer_overlap_rarity=False,
                       soft_probe_repair_offer_overlap_priming=False,
                       soft_probe_repair_offer_overlap_prime_recency=False,
                       soft_probe_repair_offer_overlap_prime_interference=False):
    """Context decision for the upcoming segment at ``next_start``.

    Same rules as :func:`context_carry_plan`, applied to a
    not-yet-decoded segment: returns the single plan entry the
    transcriber should honour (``prompt`` is None on a reset).
    """
    probe_item = {"start": float(next_start),
                  "end": float(next_start)
                  + float(next_duration_s), "text": ""}
    if next_speaker is not None:
        probe_item["speaker"] = next_speaker
    if next_overlap:
        probe_item["overlap"] = True
    if next_boundary_flip_s is not None:
        probe_item["boundary_flip_s"] = float(next_boundary_flip_s)
    probe = [*history, probe_item]
    return context_carry_plan(
        probe, max_gap_s=max_gap_s,
        max_prompt_chars=max_prompt_chars,
        speaker_return_max_gap_s=speaker_return_max_gap_s,
        mask_prompt_digits=mask_prompt_digits,
        overlap_tolerance=overlap_tolerance,
        reanchor_window_s=reanchor_window_s,
        reanchor_max_duration_s=reanchor_max_duration_s,
        reanchor_prompt_ratio=reanchor_prompt_ratio,
        boundary_fragility_s=boundary_fragility_s,
        boundary_solid_s=boundary_solid_s,
        soft_bank_decay=soft_bank_decay,
        soft_admission_margin=soft_admission_margin,
        soft_flap_penalty=soft_flap_penalty,
        soft_tenure_hangover_s=soft_tenure_hangover_s,
        soft_reuse_split=soft_reuse_split,
        soft_challenger_probation=
        soft_challenger_probation,
        soft_probe_credit=soft_probe_credit,
        soft_ticket_decay=soft_ticket_decay,
        soft_flap_one_cut=soft_flap_one_cut,
        soft_single_clock_waiver=
        soft_single_clock_waiver,
        soft_flap_two_arming=
        soft_flap_two_arming,
        soft_flap_keep_priced=
        soft_flap_keep_priced,
        soft_flap_two_half_life=
        soft_flap_two_half_life,
        soft_flap_cause_tagged=
        soft_flap_cause_tagged,
        soft_probe_workload=
        soft_probe_workload,
        soft_probe_cumulative=
        soft_probe_cumulative,
        soft_probe_allowance=
        soft_probe_allowance,
        soft_probe_drain=soft_probe_drain,
        soft_probe_escrow=soft_probe_escrow,
        soft_probe_escrow_content_gate=
        soft_probe_escrow_content_gate,
        soft_probe_correction_charge=
        soft_probe_correction_charge,
        soft_probe_repair_grading=
        soft_probe_repair_grading,
        soft_probe_repair_escalation=
        soft_probe_repair_escalation,
        soft_probe_repair_trajectory=
        soft_probe_repair_trajectory,
        soft_probe_repair_offer=
        soft_probe_repair_offer,
        soft_probe_repair_offer_overlap=
        soft_probe_repair_offer_overlap,
        soft_probe_repair_offer_overlap_rarity=
        soft_probe_repair_offer_overlap_rarity,
        soft_probe_repair_offer_overlap_priming=
        soft_probe_repair_offer_overlap_priming,
        soft_probe_repair_offer_overlap_prime_recency=
        soft_probe_repair_offer_overlap_prime_recency,
        soft_probe_repair_offer_overlap_prime_interference=
        soft_probe_repair_offer_overlap_prime_interference)[-1]


def listen_stream(chunks, sample_rate=16000, transcriber=None, vad=None,
                  stakes="normal"):
    """Yield utterances from a PCM chunk iterator as each one closes.

    Yields {"type": "segment", "segment": SpeechSegment, "event": ...}
    and, when `transcriber(segment) -> list[SenseEvent]` is given,
    follows it with {"type": "transcript", "segment": ..., "events":
    [...], "guard": {...}} whose timestamps sit on the stream
    timeline. ``guard`` is the live trust decision for that
    utterance (accept/verify/abstain at ``stakes``; see
    guard_transcript) -- computed as the utterance closes, so a
    conversational agent can ask "say that again?" immediately
    instead of acting on a hallucinated loop. Each transcript
    item also carries ``context``: the trust-gated carry decision
    honoured for that segment (see context_carry_plan) -- a long
    pause, a looped or untrusted previous utterance resets the
    prompt instead of seeding the next decode with it. A
    transcriber accepting ``initial_prompt=`` receives the
    carried prompt (or None on a reset); a plain
    ``transcriber(segment)`` keeps working unchanged.
    """
    from .routing import _bar_for
    _bar_for(stakes)  # bad stakes = ValueError, never silent
    vad = vad or StreamingVad(sample_rate=sample_rate)
    history = []
    for chunk in chunks:
        for segment in vad.feed(chunk):
            yield from _emit(segment, transcriber, stakes, history)
    for segment in vad.flush():
        yield from _emit(segment, transcriber, stakes, history)


def _wants_prompt(transcriber):
    import inspect
    try:
        params = inspect.signature(transcriber).parameters.values()
    except (TypeError, ValueError):
        return False
    return any(p.name == "initial_prompt"
               or p.kind is inspect.Parameter.VAR_KEYWORD
               for p in params)


def _emit(segment, transcriber, stakes="normal", history=None):
    yield {"type": "segment", "segment": segment,
           "event": segment.to_event()}
    if transcriber is not None and not any(segment.pcm):
        # Pre-ASR gate parity with listen(): a digital-silence
        # segment (custom VAD, forced flush) is never handed to
        # the transcriber -- silence is where ASR hallucinates.
        yield {"type": "gate", "segment": segment,
               "gate": {"gate": "pre_asr",
                        "reason": "digital_silence_segment_"
                                  "transcriber_not_run",
                        "start": round(segment.start, 3),
                        "end": round(segment.end, 3)}}
        return
    if transcriber is not None:
        history = history if history is not None else []
        context = next_context(history, segment.start)
        if _wants_prompt(transcriber):
            events = transcriber(
                segment, initial_prompt=context["prompt"])
        else:
            events = transcriber(segment)
        guard = guard_transcript(segment, events, stakes)
        history.append({
            "start": segment.start, "end": segment.end,
            "text": guard["transcript"],
            "continued": segment.continued,
            "decision": guard["decision"],
            "loop": guard["repetition"]["loop"]})
        yield {"type": "transcript", "segment": segment,
               "events": events, "guard": guard,
               "context": context}


def whisper_transcriber(model="base", language=None):
    """Real transcriber for listen_stream: Whisper per closed segment.

    Lazy — the model loads on the first segment, and a missing
    openai-whisper raises InstallHint instead of inventing text.
    Whisper timestamps are relative to the segment WAV (pre-roll
    included); they are shifted onto the stream timeline here.
    """
    from .adapters.ears import WhisperEars
    ears = WhisperEars(model)

    def transcribe(segment, initial_prompt=None):
        import os
        import tempfile
        fd, path = tempfile.mkstemp(suffix=".wav")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(segment.wav_bytes())
            events = ears.transcribe(
                path, language, initial_prompt=initial_prompt)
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
