"""Semantic turn-taking: is the speaker done, or just thinking?

A fixed silence threshold cannot win: short cuts people off
mid-thought ("I understand your point, but..."), long makes every
turn feel sluggish. Production voice stacks therefore layer a
semantic end-of-turn check over acoustic VAD -- if the partial
transcript sounds finished, commit after a short silence; if it
sounds unfinished, stretch the silence tolerance. The known
failure of that layer is language bias: classifiers calibrated on
English mis-score other languages' clause pauses as boundaries.

This is the stdlib, deterministic version of that layer. No model,
no dependency: `completeness()` reads the partial transcript for
closure cues (terminal punctuation, closing words) and dangling
cues (trailing conjunction/preposition/article/auxiliary, filler,
comma, ellipsis, unbalanced quote/bracket, abbreviation), and
`assess_turn()` turns the verdict into an adaptive silence
requirement: complete commits fast, incomplete waits long,
uncertain takes the classic middle. `eagerness` scales the whole
ladder, like hosted semantic VAD, but every number here is
inspectable and every verdict carries its reasons.

Honest limits, stated in the output: the cue lists are English.
Text with no Latin letters returns `uncertain` with reason
``language_not_covered`` instead of guessing -- the failure mode
above, refused by construction. Scores are a routing heuristic,
not a calibrated probability of completion. A lone backchannel
("uh-huh", "yeah") is flagged as such and does not steal the
turn: it waits like an incomplete utterance unless silence runs
long.
"""
import re

# Silence ladder (ms) at eagerness="normal". Complete beats the
# classic 800 ms fixed threshold by 550 ms; incomplete stretches
# past the 1.2-1.8 s band production semantic detectors use.
_BASE_SILENCE_MS = {"complete": 250, "uncertain": 800,
                    "incomplete": 1600}
_EAGERNESS = {"low": 1.6, "normal": 1.0, "high": 0.6}

# Words that cannot end a finished English clause: the speaker
# owes us the rest of the sentence.
_DANGLING = frozenset("""
and but or nor because if when while although though unless until
since so than as that which who whom whose
to of for with from at in on into onto over under between about
the a an my your his her its our their this these those
is are was were be been being am will would can could shall
should may might must have has had do does did
i he she we they
very really just also next
""".split())

_FILLERS = frozenset("um uh er erm hmm mm mhm like".split())

# Lone acknowledgements: listener signals, not turn claims.
_BACKCHANNELS = frozenset("""
uh-huh uh huh yeah yep yup mm-hmm mhm right okay ok sure wow
really exactly totally absolutely indeed
""".split())

_CLOSERS = frozenset("""
please thanks thank goodbye bye yes no done stop wait
""".split())

_ABBREVIATIONS = frozenset("""
mr mrs ms dr st sr jr vs etc e.g i.e approx dept fig no
""".split())

_WORD = re.compile(r"[a-z0-9']+")
_LATIN = re.compile(r"[a-zA-Z]")


def completeness(text):
    """Judge a partial transcript: complete / incomplete / uncertain.

    Returns {state, kind, score, reasons}; kind is utterance,
    backchannel or empty. Reasons name the exact cue that fired,
    so a caller can log *why* the agent waited or spoke.
    """
    raw = (text or "").strip()
    if not raw:
        return {"state": "uncertain", "kind": "empty", "score": 0.5,
                "reasons": ["empty_transcript"]}
    if not _LATIN.search(raw):
        return {"state": "uncertain", "kind": "utterance",
                "score": 0.5, "reasons": ["language_not_covered"]}
    words = _WORD.findall(raw.lower())
    if not words:
        return {"state": "uncertain", "kind": "empty", "score": 0.5,
                "reasons": ["no_words"]}
    joined = "-".join(words)
    if len(words) <= 2 and (joined in _BACKCHANNELS
                            or words[-1] in _BACKCHANNELS):
        return {"state": "incomplete", "kind": "backchannel",
                "score": 0.2, "reasons": ["backchannel_not_a_turn"]}
    last = words[-1]
    if words[-2:] == ["thank", "you"]:
        return _verdict("complete", "closing_phrase:thank_you")
    if raw.endswith(("...", "…")):
        return _verdict("incomplete", "trailing_ellipsis")
    if raw[-1] in ",;:—-":
        return _verdict("incomplete", "trailing_pause_punctuation")
    for open_c, close_c in (("(", ")"), ("[", "]")):
        if raw.count(open_c) > raw.count(close_c):
            return _verdict("incomplete", "unbalanced_" + open_c)
    if raw.count('"') % 2:
        return _verdict("incomplete", 'unbalanced_"')
    if last in _FILLERS:
        return _verdict("incomplete", "trailing_filler:" + last)
    if last in _DANGLING:
        return _verdict("incomplete", "dangling_word:" + last)
    if raw[-1] in ".?!":
        if raw[-1] == "." and last in _ABBREVIATIONS:
            return _verdict("uncertain", "abbreviation_period")
        return _verdict("complete", "terminal_punctuation")
    if last in _CLOSERS:
        return _verdict("complete", "closing_word:" + last)
    if len(words) == 1:
        return _verdict("uncertain", "single_word_no_punctuation")
    return _verdict("uncertain", "no_closure_cue")


def _verdict(state, reason):
    score = {"complete": 0.9, "uncertain": 0.5,
             "incomplete": 0.1}[state]
    return {"state": state, "kind": "utterance", "score": score,
            "reasons": [reason]}


def assess_turn(text, silence_ms=0, eagerness="normal"):
    """Decide commit vs wait from partial transcript + silence so far.

    `silence_ms` is how long the speaker has been quiet (from VAD).
    Returns the completeness verdict plus decision, the silence
    this state requires, and how much longer to wait. Bad
    eagerness / negative silence raise ValueError -- callers turn
    that into error data, never a guessed decision.
    """
    if eagerness not in _EAGERNESS:
        raise ValueError(
            f"eagerness must be one of {sorted(_EAGERNESS)}, "
            f"got {eagerness!r}")
    silence_ms = int(silence_ms)
    if silence_ms < 0:
        raise ValueError("silence_ms must be >= 0")
    verdict = completeness(text)
    required = round(_BASE_SILENCE_MS[verdict["state"]]
                     * _EAGERNESS[eagerness])
    wait_more = max(0, required - silence_ms)
    return {**verdict,
            "decision": "commit" if wait_more == 0 else "wait",
            "silence_ms": silence_ms,
            "required_silence_ms": required,
            "wait_more_ms": wait_more,
            "eagerness": eagerness}
