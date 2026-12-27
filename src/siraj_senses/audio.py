"""Audio signal facts from a WAV file — pure stdlib, no model needed.

Why: Whisper/Silero want 16 kHz mono, and most ASR failures are
decided before the model runs — a silent file hallucinated over, a
clipped recording whose waveform was destroyed at capture, an 8 kHz
phone call upsampled as if that added detail, a stereo call with one
speaker per channel downmixed into mush, a dead channel. Zero-model
ears: read the container and the samples, report what they honestly
prove, and name the fix. Energy is not speech: silence here means
low energy in a window, never "nobody talked" — that verdict belongs
to VAD. Compressed formats (MP3/Ogg/FLAC/M4A) are sniffed and named,
not decoded by guessing; decode to WAV first.
"""
import math
import os
import struct
from array import array

_SILENCE_DBFS = -50.0          # 20 ms window RMS below this = silence
_WINDOW_SECONDS = 0.02
_CLIP_LEVEL = 0.999            # |sample| at/above = at the rail
_TARGET_RMS_DBFS = -20.0       # speech RMS aim (NOT a LUFS measure)
_PEAK_CEILING_DBFS = -1.0      # leave encoder/inter-sample headroom


def _dbfs(ratio):
    """Amplitude ratio -> dBFS, None for digital silence (not -inf)."""
    if ratio <= 0:
        return None
    return round(20 * math.log10(ratio), 2)


def _sniff(head):
    if head[:3] == b"ID3" or head[:2] in (b"\xff\xfb", b"\xff\xf3",
                                          b"\xff\xf2"):
        return "mp3"
    if head[:4] == b"OggS":
        return "ogg"
    if head[:4] == b"fLaC":
        return "flac"
    if head[4:8] == b"ftyp":
        return "m4a/mp4"
    return None


def _decode(block, fmt, bits):
    """Interleaved samples as floats in [-1, 1]; partial tail dropped."""
    if fmt == 3:                                   # IEEE float
        code, size = ("f", 4) if bits == 32 else ("d", 8)
        a = array(code)
        a.frombytes(block[:len(block) // size * size])
        if struct.pack("=H", 1) != struct.pack("<H", 1):
            a.byteswap()
        return list(a)
    if bits == 8:                                  # unsigned PCM
        return [(b - 128) / 128 for b in block]
    if bits == 16:
        a = array("h")
        a.frombytes(block[:len(block) // 2 * 2])
        if struct.pack("=H", 1) != struct.pack("<H", 1):
            a.byteswap()
        return [v / 32768 for v in a]
    if bits == 24:
        out = []
        for i in range(0, len(block) // 3 * 3, 3):
            v = int.from_bytes(block[i:i + 3], "little", signed=True)
            out.append(v / 8388608)
        return out
    if bits == 32:
        a = array("i")
        a.frombytes(block[:len(block) // 4 * 4])
        if struct.pack("=H", 1) != struct.pack("<H", 1):
            a.byteswap()
        return [v / 2147483648 for v in a]
    return None


def _gain_suggestion(facts):
    """Crest-aware gain: loudness gain capped by peak headroom.

    RMS is not LUFS (no K-weighting, no gating), so this never
    claims a LUFS value -- it aims RMS at -20 dBFS, a speech
    level in the -16 LUFS stereo / -19 mono neighbourhood, and
    caps the gain so the peak stays under -1 dBFS. When the
    crest factor (peak - RMS) is wide, one cough eats the
    headroom: gain alone cannot reach the target, the shortfall
    is named and compression/limiting is the honest next step,
    not more gain into clipping. Silence and clipped-at-capture
    get no gain number at all: gain cannot invent signal or
    un-destroy a waveform. Suggested only, never applied.
    """
    base = {"target_rms_dbfs": _TARGET_RMS_DBFS,
            "peak_ceiling_dbfs": _PEAK_CEILING_DBFS,
            "basis": "rms_dbfs_not_lufs_no_k_weighting_no_gating",
            "applied": False}
    if facts.get("peak_dbfs") is None or facts.get("rms_dbfs") is None:
        return {**base, "suggested_gain_db": None,
                "reason": "digital_silence_gain_invents_nothing"}
    if facts.get("clipped_fraction", 0) > 0.001:
        return {**base, "suggested_gain_db": None,
                "reason": "clipped_at_capture_gain_cannot_restore"}
    loudness_gain = _TARGET_RMS_DBFS - facts["rms_dbfs"]
    headroom = _PEAK_CEILING_DBFS - facts["peak_dbfs"]
    gain = min(loudness_gain, headroom)
    shortfall = loudness_gain - gain
    return {**base,
            "suggested_gain_db": round(gain, 2),
            "crest_factor_db": round(facts["peak_dbfs"]
                                     - facts["rms_dbfs"], 2),
            "peak_limited": shortfall > 0,
            "loudness_shortfall_db": round(max(shortfall, 0.0), 2),
            "resulting_peak_dbfs": round(facts["peak_dbfs"] + gain, 2),
            "resulting_rms_dbfs": round(facts["rms_dbfs"] + gain, 2),
            "reason": ("peak_headroom_caps_gain_compression_or_"
                       "limiting_needed_not_more_gain"
                       if shortfall > 0 else
                       "gain_reaches_target_rms_under_peak_ceiling")}


def audio_facts(path):
    """Everything the WAV container + samples honestly prove.

    Returns format/rate/channels/duration, peak + RMS in dBFS,
    clipped-sample fraction, DC offset, low-energy (silence)
    fraction and longest low-energy run over 20 ms windows,
    per-channel peak/RMS with dead/split-channel detection, and an
    ASR-readiness verdict naming each fix (resample, downmix-or-
    split, too quiet, clipped at capture, narrowband). Unknown or
    compressed files say so instead of raising or inventing numbers;
    a missing file raises FileNotFoundError.
    """
    size_bytes = os.path.getsize(path)             # missing raises
    facts = {"path": str(path), "bytes": size_bytes, "format": None,
             "truncated": False, "asr_ready": False, "issues": []}
    with open(path, "rb") as f:
        head = f.read(64)
        if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            facts["format"] = _sniff(head)
            facts["issues"] = ["not_wav_decode_first" if facts["format"]
                               else "unknown_format"]
            return facts
        facts["format"] = "wav"
        f.seek(12)
        fmt = channels = rate = bits = None
        data_at = data_len = None
        while True:                                # walk RIFF chunks
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            cid, clen = hdr[:4], struct.unpack("<I", hdr[4:])[0]
            at = f.tell()
            if cid == b"fmt " and clen >= 16:
                raw = f.read(min(clen, 40))
                fmt, channels, rate = struct.unpack("<HHI", raw[:8])
                bits = struct.unpack("<H", raw[14:16])[0]
                if fmt == 0xFFFE and len(raw) >= 26:   # extensible
                    fmt = struct.unpack("<H", raw[24:26])[0]
            elif cid == b"data":
                data_at, data_len = at, clen
                break                              # samples follow
            f.seek(at + clen + (clen & 1))
        if fmt is None or data_at is None or not channels or not rate:
            facts["truncated"] = True
            facts["issues"] = ["wav_header_incomplete"]
            return facts
        encoding = {1: "pcm", 3: "float"}.get(fmt)
        facts.update(channels=channels, sample_rate=rate,
                     bits_per_sample=bits, encoding=encoding)
        if encoding is None or bits not in (8, 16, 24, 32, 64) or \
                (encoding == "pcm" and bits == 64) or \
                (encoding == "float" and bits not in (32, 64)):
            facts["issues"] = [f"unsupported_wav_encoding_{fmt}_{bits}bit"]
            return facts
        frame_bytes = channels * (bits // 8)
        declared = data_len // frame_bytes
        available = max(0, (size_bytes - data_at)) // frame_bytes
        frames = min(declared, available)
        facts["truncated"] = available < declared
        facts["frames"] = frames
        facts["duration_seconds"] = round(frames / rate, 3)

        per = [{"peak": 0.0, "sumsq": 0.0, "sum": 0.0, "clipped": 0}
               for _ in range(channels)]
        win = max(1, round(rate * _WINDOW_SECONDS))
        win_sumsq, win_frames = 0.0, 0
        silent_windows = windows = 0
        run = longest = 0
        f.seek(data_at)
        left = frames
        while left:
            take = min(left, 65536)
            block = f.read(take * frame_bytes)
            samples = _decode(block, fmt, bits)
            got = len(samples) // channels
            if not got:
                facts["truncated"] = True
                break
            for i in range(got):
                frame_sq = 0.0
                for c in range(channels):
                    v = samples[i * channels + c]
                    st = per[c]
                    if abs(v) > st["peak"]:
                        st["peak"] = abs(v)
                    st["sumsq"] += v * v
                    st["sum"] += v
                    if abs(v) >= _CLIP_LEVEL:
                        st["clipped"] += 1
                    frame_sq += v * v
                win_sumsq += frame_sq / channels
                win_frames += 1
                if win_frames == win:
                    rms = math.sqrt(win_sumsq / win_frames)
                    windows += 1
                    if rms < 10 ** (_SILENCE_DBFS / 20):
                        silent_windows += 1
                        run += 1
                        longest = max(longest, run)
                    else:
                        run = 0
                    win_sumsq, win_frames = 0.0, 0
            left -= got
        if win_frames:                             # final partial window
            rms = math.sqrt(win_sumsq / win_frames)
            windows += 1
            if rms < 10 ** (_SILENCE_DBFS / 20):
                silent_windows += 1
                longest = max(longest, run + 1)

    total = max(frames, 1)
    peak = max((c["peak"] for c in per), default=0.0)
    rms = math.sqrt(sum(c["sumsq"] for c in per) / (total * channels))
    clipped = sum(c["clipped"] for c in per)
    facts.update(
        peak_dbfs=_dbfs(peak), rms_dbfs=_dbfs(rms),
        dc_offset=round(sum(c["sum"] for c in per)
                        / (total * channels), 6),
        clipped_fraction=round(clipped / (total * channels), 6),
        silence_fraction=(round(silent_windows / windows, 4)
                          if windows else None),
        longest_silence_seconds=round(longest * _WINDOW_SECONDS, 3),
        silence_threshold_dbfs=_SILENCE_DBFS,
        per_channel=[{"peak_dbfs": _dbfs(c["peak"]),
                      "rms_dbfs": _dbfs(math.sqrt(c["sumsq"] / total)),
                      "silent": c["peak"] == 0.0} for c in per])
    silent_ch = [i for i, c in enumerate(facts["per_channel"])
                 if c["silent"]]
    facts["dead_channels"] = silent_ch if len(silent_ch) < channels \
        else list(range(channels))
    facts["split_channel_suspect"] = bool(
        channels == 2 and len(silent_ch) == 1)

    issues = []
    if frames == 0:
        issues.append("empty_no_samples")
    if peak == 0.0 and frames:
        issues.append("digital_silence_nothing_to_transcribe")
    if rate < 16000:
        issues.append("narrowband_below_16khz_upsampling_adds_nothing")
    elif rate != 16000:
        issues.append("resample_to_16khz_for_asr")
    if channels != 1:
        issues.append("split_channels_speakers_may_be_separated"
                      if facts["split_channel_suspect"]
                      else "downmix_to_mono_for_asr")
    if facts["peak_dbfs"] is not None and facts["peak_dbfs"] < -30:
        issues.append("too_quiet_peak_below_-30dbfs_normalize_level")
    if facts["clipped_fraction"] > 0.001:
        issues.append("clipped_at_capture_waveform_destroyed")
    if facts["silence_fraction"] is not None and \
            facts["silence_fraction"] > 0.9 and peak > 0:
        issues.append("mostly_low_energy_vad_before_asr")
    if facts["truncated"]:
        issues.append("truncated_data_chunk_shorter_than_declared")
    facts["issues"] = issues
    facts["asr_ready"] = not issues
    facts["gain_suggestion"] = _gain_suggestion(facts)
    facts["note"] = ("energy facts only: low energy is not proof "
                     "nobody spoke; speech verdicts belong to VAD")
    return facts
