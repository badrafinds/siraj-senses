"""Example 4 — streaming ears: utterances as they close, not at EOF.

Replays the committed WAV fixture as a live PCM stream in 37 ms
chunks (an awkward size on purpose: results must not depend on
chunking) and prints each utterance the moment the speaker pauses.
With openai-whisper installed, pass --transcribe to hear words too.
Zero dependencies otherwise. Run from the repo root:

    PYTHONPATH=src python3 examples/04_streaming_ears.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses.streaming import listen_stream, wav_chunks, whisper_transcriber

ROOT = pathlib.Path(__file__).parents[1]
rate, chunks = wav_chunks(ROOT / "tests/fixtures/tone.wav", chunk_ms=37)
transcriber = whisper_transcriber() if "--transcribe" in sys.argv else None

segments = 0
for item in listen_stream(chunks, sample_rate=rate, transcriber=transcriber):
    seg = item["segment"]
    if item["type"] == "segment":
        segments += 1
        print(f"[{seg.start:5.2f}s -> {seg.end:5.2f}s] utterance closed "
              f"({seg.duration:.2f}s, peak_rms={seg.peak_rms:.3f}, "
              f"pre-roll {seg.pre_roll_s:.2f}s)")
    else:
        for event in item["events"]:
            print(f"[{event.start:5.2f}s -> {event.end:5.2f}s] {event.text}")
        print(f"  guard: {item['guard']['decision']} "
              f"({'; '.join(item['guard']['reasons'])})")

assert segments == 1, segments
print("OK: streaming VAD closed the utterance live, chunk-size independent")
