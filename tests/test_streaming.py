"""Streaming ears: chunked PCM in, utterances out as they close.

Synthetic PCM only (silence / loud tone), stdlib only — the state
machine must be proven without any model installed.
"""
import math
import pathlib
import struct
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import StreamingVad, listen_stream, dispatch, tool_schemas
from siraj_senses.events import SenseEvent, Modality
from siraj_senses.streaming import wav_chunks

RATE = 16000
FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def pcm(seconds, amplitude=0.0, freq=440.0):
    n = int(RATE * seconds)
    return struct.pack(
        f"<{n}h",
        *[int(amplitude * 32767 * math.sin(2 * math.pi * freq * i / RATE))
          for i in range(n)])


def conversation():
    # 0.5s quiet, 1.0s speech, 1.0s quiet, 0.6s speech, 0.8s quiet
    return (pcm(0.5) + pcm(1.0, 0.5) + pcm(1.0)
            + pcm(0.6, 0.5, 660.0) + pcm(0.8))


def chunked(data, chunk_ms):
    step = int(RATE * chunk_ms / 1000) * 2
    return [data[i:i + step] for i in range(0, len(data), step)]


class StreamingVadTests(unittest.TestCase):
    def segments(self, data, chunk_ms=100, **kw):
        vad = StreamingVad(sample_rate=RATE, **kw)
        out = []
        for chunk in chunked(data, chunk_ms):
            out += vad.feed(chunk)
        return out + vad.flush()

    def test_two_utterances_with_honest_timestamps(self):
        segs = self.segments(conversation())
        self.assertEqual(len(segs), 2)
        self.assertAlmostEqual(segs[0].start, 0.5, delta=0.06)
        self.assertAlmostEqual(segs[0].end, 1.5, delta=0.06)
        self.assertAlmostEqual(segs[1].start, 2.5, delta=0.06)
        self.assertAlmostEqual(segs[1].end, 3.1, delta=0.06)
        self.assertEqual(segs[0].to_event().source, "streaming-energy-vad")
        self.assertGreater(segs[0].pre_roll_s, 0)

    def test_chunk_size_never_changes_the_answer(self):
        data = conversation()
        reference = [(s.start, s.end) for s in self.segments(data, 1000)]
        for chunk_ms in (10, 37, 100, 333):
            self.assertEqual(
                [(s.start, s.end) for s in self.segments(data, chunk_ms)],
                reference, f"chunk_ms={chunk_ms}")

    def test_segment_closes_before_stream_ends(self):
        # The point of streaming: first utterance surfaces mid-feed,
        # while the second speaker turn has not even arrived.
        vad = StreamingVad(sample_rate=RATE)
        early = vad.feed(pcm(0.5) + pcm(1.0, 0.5) + pcm(1.0))
        self.assertEqual(len(early), 1)
        self.assertAlmostEqual(early[0].end, 1.5, delta=0.06)

    def test_short_breath_does_not_split_utterance(self):
        data = pcm(0.3) + pcm(0.5, 0.5) + pcm(0.2) + pcm(0.5, 0.5) + pcm(1.0)
        self.assertEqual(len(self.segments(data)), 1)

    def test_click_is_dropped_not_an_utterance(self):
        data = pcm(0.5) + pcm(0.03, 0.9) + pcm(1.0)
        self.assertEqual(self.segments(data), [])

    def test_monologue_is_cut_at_max_segment(self):
        data = pcm(0.2) + pcm(2.6, 0.5) + pcm(1.0)
        segs = self.segments(data, max_segment_s=1.0)
        self.assertGreaterEqual(len(segs), 3)
        self.assertTrue(segs[0].continued)
        self.assertAlmostEqual(segs[0].duration, 1.0, delta=0.1)
        self.assertAlmostEqual(segs[1].start, segs[0].end, delta=0.1)

    def test_flush_closes_speech_still_open_at_stream_end(self):
        segs = self.segments(pcm(0.3) + pcm(0.8, 0.5))
        self.assertEqual(len(segs), 1)
        self.assertAlmostEqual(segs[0].end, 1.1, delta=0.06)

    def test_silence_yields_nothing_and_odd_chunk_refused(self):
        self.assertEqual(self.segments(pcm(2.0)), [])
        with self.assertRaises(ValueError):
            StreamingVad(sample_rate=RATE).feed(b"\x00")

    def test_segment_pcm_is_a_valid_wav(self):
        seg = self.segments(conversation())[0]
        self.assertTrue(seg.wav_bytes().startswith(b"RIFF"))
        # pre-roll + speech + hangover tail, so Whisper hears context
        self.assertGreater(len(seg.pcm), int(seg.duration * RATE) * 2)


class ListenStreamTests(unittest.TestCase):
    def test_transcriber_runs_per_closed_segment(self):
        seen = []

        def fake_transcriber(segment):
            seen.append(segment.start)
            return [SenseEvent(Modality.SPEECH, "speech", 1.0,
                               text=f"turn at {segment.start:.1f}",
                               start=segment.start, end=segment.end,
                               source="fake-for-test")]

        items = list(listen_stream(chunked(conversation(), 100),
                                   sample_rate=RATE,
                                   transcriber=fake_transcriber))
        kinds = [i["type"] for i in items]
        self.assertEqual(kinds, ["segment", "transcript",
                                 "segment", "transcript"])
        self.assertEqual(len(seen), 2)

    def test_tool_on_real_fixture_and_error_data(self):
        self.assertIn("senses_stream_listen",
                      [t["name"] for t in tool_schemas()])
        out = dispatch("senses_stream_listen",
                       {"audio_path": str(FIXTURES / "tone.wav"),
                        "chunk_ms": 37})
        self.assertEqual(len(out["segments"]), 1)
        self.assertAlmostEqual(out["segments"][0]["start"], 0.99, delta=0.06)
        self.assertFalse(out["transcribed"])
        missing = dispatch("senses_stream_listen",
                           {"audio_path": "/no/such/call.wav"})
        self.assertEqual(missing["error"], "audio_not_found")
        not_wav = dispatch("senses_stream_listen",
                           {"audio_path": str(FIXTURES / "invoice.html")})
        self.assertEqual(not_wav["error"], "audio_unreadable")

    def test_transcribe_without_whisper_hints_never_fakes(self):
        import importlib.util
        if importlib.util.find_spec("whisper") is not None:
            self.skipTest("whisper installed; hint path not exercised")
        out = dispatch("senses_stream_listen",
                       {"audio_path": str(FIXTURES / "tone.wav"),
                        "transcribe": True})
        self.assertEqual(len(out["segments"]), 1)   # real segments kept
        self.assertFalse(out["transcribed"])
        self.assertIn("openai-whisper", out["hint"])
        self.assertEqual(out["fusion"]["summary"]["transcript"], "")

    def test_wav_chunks_rejects_non_wav(self):
        with self.assertRaises(ValueError):
            wav_chunks(FIXTURES / "invoice.html")


if __name__ == "__main__":
    unittest.main()
