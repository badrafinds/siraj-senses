"""Zero-model ears: audio_facts on synthetic WAVs, honest verdicts."""
import math
import pathlib
import struct
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import audio_facts, dispatch, tool_schemas


def write_wav(samples, rate=16000, channels=1, width=2):
    f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    with wave.open(f.name, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        if width == 2:
            w.writeframes(b"".join(struct.pack("<h", s) for s in samples))
        elif width == 1:
            w.writeframes(bytes(samples))
        elif width == 3:
            w.writeframes(b"".join(
                s.to_bytes(3, "little", signed=True) for s in samples))
    return f.name


def tone(seconds=0.5, rate=16000, amp=16000, freq=440):
    return [int(amp * math.sin(2 * math.pi * freq * i / rate))
            for i in range(int(seconds * rate))]


class TestAudioFacts(unittest.TestCase):
    def test_ready_16k_mono(self):
        facts = audio_facts(write_wav(tone()))
        self.assertEqual(facts["format"], "wav")
        self.assertEqual(facts["sample_rate"], 16000)
        self.assertEqual(facts["duration_seconds"], 0.5)
        self.assertTrue(facts["asr_ready"], facts["issues"])
        self.assertAlmostEqual(facts["peak_dbfs"], -6.22, delta=0.1)
        self.assertEqual(facts["silence_fraction"], 0.0)

    def test_digital_silence_named_not_transcribed(self):
        facts = audio_facts(write_wav([0] * 16000))
        self.assertIsNone(facts["peak_dbfs"])      # never -inf
        self.assertEqual(facts["silence_fraction"], 1.0)
        self.assertEqual(facts["longest_silence_seconds"], 1.0)
        self.assertIn("digital_silence_nothing_to_transcribe",
                      facts["issues"])
        self.assertFalse(facts["asr_ready"])

    def test_clipped_at_capture(self):
        facts = audio_facts(write_wav([32767, -32768] * 8000))
        self.assertEqual(facts["clipped_fraction"], 1.0)
        self.assertIn("clipped_at_capture_waveform_destroyed",
                      facts["issues"])

    def test_stereo_dead_channel_split_suspect(self):
        interleaved = []
        for s in tone():
            interleaved += [s, 0]
        facts = audio_facts(write_wav(interleaved, channels=2))
        self.assertEqual(facts["dead_channels"], [1])
        self.assertTrue(facts["split_channel_suspect"])
        self.assertIn("split_channels_speakers_may_be_separated",
                      facts["issues"])

    def test_narrowband_and_resample_named(self):
        narrow = audio_facts(write_wav(tone(rate=8000), rate=8000))
        self.assertIn("narrowband_below_16khz_upsampling_adds_nothing",
                      narrow["issues"])
        wide = audio_facts(write_wav(tone(rate=44100), rate=44100))
        self.assertIn("resample_to_16khz_for_asr", wide["issues"])

    def test_too_quiet_and_mostly_silence(self):
        quiet = audio_facts(write_wav(tone(amp=100)))
        self.assertIn("too_quiet_peak_below_-30dbfs_normalize_level",
                      quiet["issues"])
        sparse = audio_facts(write_wav([0] * 15200 + tone(0.05)))
        self.assertGreater(sparse["silence_fraction"], 0.9)
        self.assertIn("mostly_low_energy_vad_before_asr",
                      sparse["issues"])

    def test_8bit_and_24bit_pcm(self):
        f8 = audio_facts(write_wav([128 + (s >> 8) for s in tone()],
                                   width=1))
        self.assertEqual(f8["bits_per_sample"], 8)
        self.assertTrue(f8["asr_ready"], f8["issues"])
        f24 = audio_facts(write_wav([s << 8 for s in tone()], width=3))
        self.assertEqual(f24["bits_per_sample"], 24)
        self.assertTrue(f24["asr_ready"], f24["issues"])

    def test_float_wav_and_truncated(self):
        samples = [0.5 * math.sin(i / 10) for i in range(16000)]
        data = b"".join(struct.pack("<f", s) for s in samples)
        fmt = struct.pack("<HHIIHH", 3, 1, 16000, 64000, 4, 32)
        riff = (b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE"
                + b"fmt " + struct.pack("<I", 16) + fmt
                + b"data" + struct.pack("<I", len(data)) + data)
        with tempfile.NamedTemporaryFile(suffix=".wav",
                                         delete=False) as f:
            f.write(riff)
            path = f.name
        facts = audio_facts(path)
        self.assertEqual(facts["encoding"], "float")
        self.assertTrue(facts["asr_ready"], facts["issues"])
        with open(path, "r+b") as f:               # chop the data
            f.truncate(len(riff) - 8000)
        cut = audio_facts(path)
        self.assertTrue(cut["truncated"])
        self.assertIn("truncated_data_chunk_shorter_than_declared",
                      cut["issues"])

    def test_compressed_named_not_decoded_unknown_says_so(self):
        with tempfile.NamedTemporaryFile(suffix=".mp3",
                                         delete=False) as f:
            f.write(b"ID3" + b"\x00" * 100)
            mp3 = f.name
        facts = audio_facts(mp3)
        self.assertEqual(facts["format"], "mp3")
        self.assertEqual(facts["issues"], ["not_wav_decode_first"])
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"not audio at all, honestly")
            junk = f.name
        self.assertIsNone(audio_facts(junk)["format"])

    def test_tool_and_cli_surface(self):
        names = [t["name"] for t in tool_schemas()]
        self.assertIn("senses_audio_facts", names)
        out = dispatch("senses_audio_facts",
                       {"audio_path": write_wav(tone())})
        self.assertTrue(out["asr_ready"])
        missing = dispatch("senses_audio_facts",
                           {"audio_path": "/no/such/file.wav"})
        self.assertEqual(missing["error"], "audio_not_found")
        with self.assertRaises(FileNotFoundError):
            audio_facts("/no/such/file.wav")


if __name__ == "__main__":
    unittest.main()
