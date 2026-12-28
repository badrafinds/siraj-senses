"""Audio signal facts from a WAV file — pure stdlib, no model needed.

Why: Whisper/Silero want 16 kHz mono, and most ASR failures are
decided before the model runs — a silent file hallucinated over, a
clipped recording whose waveform was destroyed at capture, an 8 kHz
phone call upsampled as if that added detail, a stereo call with one
speaker per channel downmixed into mush, a dead channel. Zero-model
ears: read the container and the samples, report what they honestly
prove, and name the fix. Energy is not speech: silence here means
low energy in a window, never "nobody talked" — that verdict belongs
to VAD. Compressed formats are sniffed and named, not decoded by
guessing; decode to WAV first for signal facts. MP3/FLAC/Ogg
still get a container census + share_gate (run #36/#37).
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
            if facts["format"] == "mp3":
                facts.update(_mp3_container(path, size_bytes))
            elif facts["format"] == "flac":
                facts.update(_flac_container(path, size_bytes))
            elif facts["format"] == "ogg":
                facts.update(_ogg_container(path, size_bytes))
            return facts
        facts["format"] = "wav"
        facts.update(_wav_container(path, size_bytes))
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
                if len(raw) < 16:
                    break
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


# --- Audio container ladder + selective stripper (run #36) ----------
# A recording is a container too. Players decode fmt/data (WAV) or
# MPEG frames (MP3) and silently skip everything else, so LIST INFO
# tags, bext originator/UMID, iXML scene/take notes, _PMX XMP, an
# embedded id3 chunk, unknown chunks and bytes appended after the
# RIFF logical end travel invisibly when an agent re-shares the
# file; MP3 carries ID3v2 frames (cover art, comments, lyrics,
# GEOB embedded objects, PRIV) in front and a 128-byte ID3v1 TAG /
# APE tag behind. Census is PRESENCE ONLY: tag values, comments and
# originator names are never echoed. Structural walk only, capped.
# The stripper is the fix beside the gate: container-level filter,
# sample/frame payload copied verbatim and SHA-256 proven, C2PA
# provenance kept by default (blanket stripping silently ends the
# credential chain). Sample-hidden data (LSB stego in PCM, audio
# watermarks) survives any container strip; the receipt says so.
import hashlib

_TRAILING_MAGIC = [
    (b"MZ", "program_pe", 5), (b"\x7fELF", "program_elf", 5),
    (b"#!", "script_shebang", 5),
    (bytes.fromhex("feedface"), "program_macho", 5),
    (bytes.fromhex("cffaedfe"), "program_macho", 5),
    (b"PK\x03\x04", "archive_zip_polyglot", 4),
    (b"Rar!", "archive_rar", 4), (b"7z\xbc\xaf", "archive_7z", 4),
    (b"\x1f\x8b", "archive_gzip", 4),
    (b"%PDF", "document_pdf", 3),
    (bytes.fromhex("d0cf11e0"), "document_ole", 3),
    (b"RIFF", "nested_riff", 3), (b"fLaC", "nested_flac", 3),
    (b"ID3", "nested_id3", 3),
]
_WAV_KEEP = {b"fmt ", b"fact", b"data"}
_WAV_KNOWN = _WAV_KEEP | {
    b"LIST", b"bext", b"iXML", b"_PMX", b"id3 ", b"ID3 ", b"c2pa",
    b"JUNK", b"junk", b"PAD ", b"FLLR", b"cue ", b"smpl", b"inst",
    b"acid", b"adtl", b"wavl", b"slnt", b"ds64", b"RF64", b"qlty",
    b"levl", b"link", b"axml", b"chna", b"SCDA"}
_WAV_LEAK_CHUNKS = {b"bext": ("bext_originator_time_umid", 3),
                    b"iXML": ("ixml_production_notes", 3),
                    b"_PMX": ("xmp_packet", 2),
                    b"id3 ": ("id3_tag", 2), b"ID3 ": ("id3_tag", 2),
                    b"axml": ("axml_metadata", 2)}
_ID3_LEAK_FRAMES = {"APIC": ("cover_art", 2), "PIC": ("cover_art", 2),
                    "PRIV": ("priv_frame", 3), "COMM": ("comment", 2),
                    "COM": ("comment", 2), "USLT": ("lyrics", 2),
                    "ULT": ("lyrics", 2), "TXXX": ("custom_text", 2),
                    "WXXX": ("custom_url", 2),
                    "GEOB": ("embedded_object", 4),
                    "GOB": ("embedded_object", 4),
                    "AENC": ("audio_encryption", 3)}


def _magic_rank(head):
    for prefix, kind, rank in _TRAILING_MAGIC:
        if head.startswith(prefix):
            return kind, rank
    if head.strip() and all(9 <= c < 127 or c in (10, 13)
                            for c in head.strip()):
        return "text", 2
    return "unknown_bytes", 2


def _gate(leak_rank, trailing_rank):
    return ("do_not_share_trailing_payload" if trailing_rank >= 3 else
            "strip_metadata_first" if leak_rank >= 2 else
            "inspect_trailing_bytes_first" if trailing_rank == 2 else
            "ok_no_trailing_or_leak_found")


def _wav_chunks(f, size_bytes):
    """(chunks, logical_end, truncated) by structural RIFF walk."""
    f.seek(4)
    riff_size = struct.unpack("<I", f.read(4))[0]
    declared_end = 8 + riff_size
    logical_end = declared_end if 12 <= declared_end <= size_bytes \
        else None
    walk_end = logical_end if logical_end is not None else size_bytes
    chunks, truncated, at = [], False, 12
    while at + 8 <= walk_end and len(chunks) < 256:
        f.seek(at)
        hdr = f.read(8)
        cid, clen = hdr[:4], struct.unpack("<I", hdr[4:])[0]
        end = at + 8 + clen
        if end > size_bytes:
            truncated = True
            chunks.append((cid, at, clen))
            break
        chunks.append((cid, at, clen))
        at = end + (clen & 1)
    if logical_end is None:
        logical_end = min(at, size_bytes)
    return chunks, logical_end, truncated


def _wav_container(path, size_bytes):
    leaks, census = [], {}
    leak_rank = 0
    with open(path, "rb") as f:
        chunks, logical_end, truncated = _wav_chunks(f, size_bytes)
        census["chunks"] = [
            {"id": cid.decode("latin1").strip(), "bytes": clen}
            for cid, _at, clen in chunks]
        meta_bytes = 0
        for cid, at, clen in chunks:
            if cid not in _WAV_KEEP:
                meta_bytes += 8 + clen + (clen & 1)
            if cid == b"LIST" and clen >= 4:
                f.seek(at + 8)
                if f.read(4) == b"INFO":
                    keys, sub = [], at + 12
                    list_end = min(at + 8 + clen, size_bytes)
                    while sub + 8 <= list_end and len(keys) < 64:
                        f.seek(sub)
                        shdr = f.read(8)
                        slen = struct.unpack("<I", shdr[4:])[0]
                        keys.append(shdr[:4].decode("latin1").strip())
                        sub += 8 + slen + (slen & 1)
                    census["list_info_keys"] = keys
                    leaks.append("list_info_tags")
                    leak_rank = max(leak_rank, 2)
                else:
                    census.setdefault("list_types", []).append(
                        "non_info")
            elif cid in _WAV_LEAK_CHUNKS:
                name, rank = _WAV_LEAK_CHUNKS[cid]
                leaks.append(name)
                leak_rank = max(leak_rank, rank)
            elif cid == b"c2pa":
                census["c2pa_provenance"] = True
            elif cid in (b"JUNK", b"junk", b"PAD ", b"FLLR"):
                f.seek(at + 8)
                probe = f.read(min(clen, 4096))
                census["filler_bytes"] = census.get(
                    "filler_bytes", 0) + clen
                if any(probe):
                    leaks.append("nonzero_filler_chunk")
                    leak_rank = max(leak_rank, 3)
            elif cid not in _WAV_KNOWN:
                leaks.append("unknown_chunk:"
                             + cid.decode("latin1").strip())
                leak_rank = max(leak_rank,
                                3 if clen >= 1024 else 2)
        census["metadata_bytes"] = meta_bytes
        if meta_bytes >= 1024 and size_bytes \
                and meta_bytes / size_bytes >= 0.5:
            leaks.append("metadata_majority_of_file")
            leak_rank = max(leak_rank, 3)
        trailing = size_bytes - logical_end
        trailing_rank, trailing_magic = 0, None
        if trailing > 0:
            f.seek(logical_end)
            head = f.read(512)
            if head.startswith(b"TAG") and trailing == 128:
                trailing_magic, trailing_rank = "id3v1_tag", 2
                leaks.append("id3v1_tag")
                leak_rank = max(leak_rank, 2)
            else:
                trailing_magic, trailing_rank = _magic_rank(head)
                if trailing_rank == 2 and trailing >= 1024 \
                        and trailing / size_bytes >= 0.5:
                    trailing_rank = 3
                    trailing_magic += "_majority_of_file"
    return {"logical_end": logical_end, "trailing_bytes": trailing,
            "trailing_share": round(trailing / size_bytes, 4)
            if size_bytes else 0,
            "trailing_magic": trailing_magic,
            "trailing_rank": trailing_rank,
            "metadata_leaks": sorted(set(leaks)),
            "metadata_census": census,
            "metadata_leak_rank": leak_rank,
            "container_truncated": truncated,
            "share_gate": _gate(leak_rank, trailing_rank),
            "container_basis": "structural RIFF chunk walk to "
            "declared logical end; presence-only census, tag "
            "values never echoed"}


def _id3v2_span(f, size_bytes):
    """(tag_bytes, frame_ids, leak_rank, leaks) or (0, [], 0, [])."""
    f.seek(0)
    head = f.read(10)
    if len(head) < 10 or head[:3] != b"ID3":
        return 0, [], 0, []
    major, flags = head[3], head[5]
    if any(b & 0x80 for b in head[6:10]):
        return 0, [], 0, []
    tag_size = ((head[6] & 0x7F) << 21 | (head[7] & 0x7F) << 14
                | (head[8] & 0x7F) << 7 | (head[9] & 0x7F))
    total = 10 + tag_size + (10 if flags & 0x10 else 0)
    frames, leaks, leak_rank, at = [], [], 0, 10
    tag_end = min(10 + tag_size, size_bytes)
    while at + (6 if major == 2 else 10) <= tag_end \
            and len(frames) < 128:
        f.seek(at)
        if major == 2:
            hdr = f.read(6)
            fid = hdr[:3].decode("latin1")
            flen = int.from_bytes(hdr[3:6], "big")
            step = 6 + flen
        else:
            hdr = f.read(10)
            fid = hdr[:4].decode("latin1")
            if major >= 4:
                if any(b & 0x80 for b in hdr[4:8]):
                    break
                flen = ((hdr[4] & 0x7F) << 21 | (hdr[5] & 0x7F) << 14
                        | (hdr[6] & 0x7F) << 7 | (hdr[7] & 0x7F))
            else:
                flen = struct.unpack(">I", hdr[4:8])[0]
            step = 10 + flen
        if not fid.strip("\x00 ") or flen < 0 or at + step > tag_end:
            break
        frames.append(fid)
        if fid in _ID3_LEAK_FRAMES:
            name, rank = _ID3_LEAK_FRAMES[fid]
            leaks.append(name)
            leak_rank = max(leak_rank, rank)
        elif fid.startswith("T") or fid.startswith("W"):
            leaks.append("text_or_url_frame")
            leak_rank = max(leak_rank, 2)
        at += step
    if frames:
        leak_rank = max(leak_rank, 2)
        leaks.append("id3v2_tag")
    return total, frames, leak_rank, leaks


def _mp3_spans(f, size_bytes):
    """(audio_start, audio_end, census, leaks, leak_rank)."""
    tag_bytes, frames, leak_rank, leaks = _id3v2_span(f, size_bytes)
    census = {"id3v2_bytes": tag_bytes, "id3v2_frames": frames}
    end = size_bytes
    if size_bytes >= 128:
        f.seek(size_bytes - 128)
        if f.read(3) == b"TAG":
            census["id3v1_tag"] = True
            leaks.append("id3v1_tag")
            leak_rank = max(leak_rank, 2)
            end -= 128
    if end >= 32:
        f.seek(end - 32)
        foot = f.read(32)
        if foot[:8] == b"APETAGEX":
            ape_size = struct.unpack("<I", foot[12:16])[0]
            census["ape_tag_bytes"] = ape_size + 32
            leaks.append("ape_tag")
            leak_rank = max(leak_rank, 2)
            end -= ape_size + 32
    return tag_bytes, max(end, tag_bytes), census, leaks, leak_rank


def _mp3_container(path, size_bytes):
    with open(path, "rb") as f:
        start, end, census, leaks, leak_rank = _mp3_spans(
            f, size_bytes)
    meta = size_bytes - max(end - start, 0)
    if meta >= 1024 and size_bytes and meta / size_bytes >= 0.5:
        leaks.append("metadata_majority_of_file")
        leak_rank = max(leak_rank, 3)
    census["metadata_bytes"] = meta
    return {"logical_end": end, "trailing_bytes": size_bytes - end,
            "trailing_share": round((size_bytes - end) / size_bytes, 4)
            if size_bytes else 0,
            "trailing_magic": None, "trailing_rank": 0,
            "metadata_leaks": sorted(set(leaks)),
            "metadata_census": census,
            "metadata_leak_rank": leak_rank,
            "container_truncated": end <= start,
            "share_gate": _gate(leak_rank, 0),
            "container_basis": "ID3v2 frame census + ID3v1/APE "
            "tail spans; presence-only, tag values never echoed"}


def _hash_range(f, start, length):
    h, left = hashlib.sha256(), length
    f.seek(start)
    while left:
        block = f.read(min(left, 262144))
        if not block:
            break
        h.update(block)
        left -= len(block)
    return h.hexdigest()


def strip_audio_metadata(path, output_path, keep_provenance=True):
    """Losslessly strip audio metadata + trailing bytes; receipt.

    WAV: keep fmt/fact/data (and the c2pa provenance chunk by
    default), drop LIST INFO/bext/iXML/_PMX/id3/unknown/filler
    chunks and bytes after the RIFF logical end, RIFF size fixed.
    MP3: drop ID3v2/ID3v1/APE tags, MPEG frames verbatim.
    FLAC: keep STREAMINFO/SEEKTABLE + frames verbatim.
    Ogg: empty comment packets, re-page (CRC recomputed, chain
    links kept -- deleting a link deletes audio). Payload
    SHA-256 is recomputed on input and output and audio_facts is
    re-run on the output. Refuses in-place, unknown formats and
    truncated containers with no output written. Sample-hidden
    data (LSB stego, watermark) is NOT removed; receipt says so.
    """
    if os.path.realpath(path) == os.path.realpath(output_path):
        raise ValueError("refusing in-place strip: output must "
                         "differ from input")
    size_bytes = os.path.getsize(path)             # missing raises
    before = audio_facts(path)
    fmt = before.get("format")
    if fmt not in ("wav", "mp3", "flac", "ogg"):
        raise ValueError(f"cannot strip {fmt or 'unknown'} audio "
                         "losslessly here; WAV/MP3/FLAC/Ogg only, "
                         "nothing written")
    if before.get("container_truncated"):
        raise ValueError("truncated container; refusing to strip, "
                         "nothing written")
    removed, kept, warnings = [], [], []
    with open(path, "rb") as f:
        if fmt == "wav":
            chunks, _end, _trunc = _wav_chunks(f, size_bytes)
            ids = [c[0] for c in chunks]
            if b"fmt " not in ids or b"data" not in ids:
                raise ValueError("wav without fmt/data; nothing "
                                 "written")
            data_at, data_len = next(
                (at + 8, clen) for cid, at, clen in chunks
                if cid == b"data")
            payload_before = _hash_range(f, data_at, data_len)
            body = bytearray(b"WAVE")
            for cid, at, clen in chunks:
                keep = cid in _WAV_KEEP or (
                    cid == b"c2pa" and keep_provenance)
                label = cid.decode("latin1").strip()
                if not keep:
                    removed.append(f"chunk:{label}:{clen}")
                    if cid == b"c2pa":
                        warnings.append(
                            "provenance_removed_c2pa_chain_ended")
                    continue
                kept.append(f"chunk:{label}")
                f.seek(at)
                body += f.read(8 + clen + (clen & 1))
            out = b"RIFF" + struct.pack("<I", len(body)) + bytes(body)
            with open(output_path, "wb") as g:
                g.write(out)
        elif fmt == "flac":
            blocks, frames_at, _t = _flac_blocks(f, size_bytes)
            if not blocks or blocks[0][0] != 0 \
                    or frames_at >= size_bytes:
                raise ValueError("flac without streaminfo/frames; "
                                 "nothing written")
            payload_before = _hash_range(
                f, frames_at, size_bytes - frames_at)
            kept_blocks = [(t, at, n) for t, at, n in blocks
                           if t in (0, 3)]
            out = bytearray(b"fLaC")
            for i, (t, at, n) in enumerate(kept_blocks):
                f.seek(at + 4)
                data = f.read(n)
                last = 0x80 if i == len(kept_blocks) - 1 else 0
                out += bytes([last | t]) + n.to_bytes(3, "big") + data
                kept.append(f"block:{_FLAC_BLOCKS[t]}")
            for t, at, n in blocks:
                if t not in (0, 3):
                    removed.append(
                        f"block:{_FLAC_BLOCKS.get(t, t)}:{n}")
            warnings.append("tags_picture_cuesheet_removed")
            f.seek(frames_at)
            with open(output_path, "wb") as g:
                g.write(bytes(out))
                left = size_bytes - frames_at
                while left:
                    block = f.read(min(left, 262144))
                    if not block:
                        break
                    g.write(block)
                    left -= len(block)
        elif fmt == "ogg":
            streams, _pages, _trail = _ogg_streams(path, size_bytes)
            if not streams or any(
                    s["crc_mismatches"] or s["seq_gaps"]
                    for s in streams):
                raise ValueError("ogg pages corrupt (crc/sequence); "
                                 "refusing to re-page, nothing "
                                 "written")
            def payload_hash(streams_):
                h = hashlib.sha256()
                for st in streams_:
                    for packet, _g in st["packets"]:
                        if not _is_metadata_packet(st, packet):
                            h.update(packet)
                return h.hexdigest()
            payload_before = payload_hash(streams)
            out = bytearray()
            for st in streams:
                new_packets = []
                for packet, granule in st["packets"]:
                    kind, _keys = _comment_packet(packet)
                    if kind == "vorbis":
                        packet = b"\x03vorbis" + struct.pack(
                            "<II", 0, 0) + b"\x01"
                        removed.append("vorbis_comment_packet")
                    elif kind == "opus":
                        packet = b"OpusTags" + struct.pack(
                            "<II", 0, 0)
                        removed.append("opus_tags_packet")
                    elif kind == "flac":
                        packet = bytes([packet[0] & 0x80 | 1]) \
                            + packet[1:4] + b"\x00" * (len(packet) - 4)
                        removed.append("flac_comment_block_zeroed")
                    new_packets.append((packet, granule))
                st = {**st, "packets": new_packets}
                out += _repage_stream(st)
                kept.append(f"stream:{st['codec']}")
            if before.get("metadata_census", {}).get(
                    "chain_links", 1) > 1:
                warnings.append(
                    "chained_links_kept_deleting_a_link_deletes_"
                    "audio_caller_decides")
            warnings.append("comment_packets_emptied_pages_rebuilt")
            with open(output_path, "wb") as g:
                g.write(bytes(out))
        else:
            start, end, census, _l, _r = _mp3_spans(f, size_bytes)
            f.seek(start)
            sync = f.read(2)
            if len(sync) < 2 or sync[0] != 0xFF \
                    or sync[1] & 0xE0 != 0xE0:
                raise ValueError("no MPEG frame sync after tags; "
                                 "nothing written")
            payload_before = _hash_range(f, start, end - start)
            if census["id3v2_bytes"]:
                removed.append(f"id3v2:{census['id3v2_bytes']}")
            if census.get("id3v1_tag"):
                removed.append("id3v1:128")
            if census.get("ape_tag_bytes"):
                removed.append(f"ape:{census['ape_tag_bytes']}")
            kept.append("mpeg_frames")
            warnings.append("tags_and_cover_art_removed")
            with open(output_path, "wb") as g:
                left = end - start
                f.seek(start)
                while left:
                    block = f.read(min(left, 262144))
                    if not block:
                        break
                    g.write(block)
                    left -= len(block)
    after = audio_facts(output_path)
    out_size = os.path.getsize(output_path)
    with open(output_path, "rb") as f:
        if fmt == "wav":
            chunks, _e, _t = _wav_chunks(f, out_size)
            at, clen = next((a + 8, c) for cid, a, c in chunks
                            if cid == b"data")
            payload_after = _hash_range(f, at, clen)
        elif fmt == "flac":
            _b, frames_at, _t = _flac_blocks(f, out_size)
            payload_after = _hash_range(
                f, frames_at, out_size - frames_at)
        elif fmt == "ogg":
            streams_after, _p, _tr = _ogg_streams(
                output_path, out_size)
            h = hashlib.sha256()
            for st in streams_after:
                for packet, _g in st["packets"]:
                    if not _is_metadata_packet(st, packet):
                        h.update(packet)
            payload_after = h.hexdigest()
        else:
            payload_after = _hash_range(f, 0, out_size)
    identical = payload_before == payload_after
    if before.get("trailing_bytes") and fmt in ("wav", "ogg"):
        removed.append(f"trailing_bytes:{before['trailing_bytes']}")
    if keep_provenance and before.get("metadata_census", {}).get(
            "c2pa_provenance"):
        warnings.append("provenance_kept_binding_not_verified_"
                        "may_need_resign")
    verdict = ("clean_payload_identical" if identical
               and after.get("share_gate")
               == "ok_no_trailing_or_leak_found"
               else "inspect_receipt")
    return {"format": fmt, "output_path": str(output_path),
            "bytes_before": size_bytes, "bytes_after": out_size,
            "removed": removed, "kept": kept, "warnings": warnings,
            "trailing_bytes_removed":
                (before.get("trailing_bytes") or 0)
                if fmt in ("wav", "ogg") else 0,
            "payload_sha256_before": payload_before,
            "payload_sha256_after": payload_after,
            "payload_identical": identical,
            "share_gate_before": before.get("share_gate"),
            "share_gate_after": after.get("share_gate"),
            "verdict": verdict,
            "boundary": "container strip only: sample-hidden data "
            "(LSB stego in PCM, audio watermark) is not removed"}


# --- FLAC/Ogg container mirror (run #37) ---------------------------
# Run #36 extension (a). FLAC metadata blocks (RFC 9639): readers
# skip APPLICATION / CUESHEET / PICTURE / reserved blocks and the
# Vorbis comment (LOCATION/CONTACT/DESCRIPTION keys, base64 cover
# in METADATA_BLOCK_PICTURE) rides along on re-share; PADDING is
# specified zero, so nonzero padding is a hiding place exactly
# like WAV JUNK. Ogg is pages, not frames: a chained file (BOS
# after every earlier EOS) is a second logical stream many
# agents never notice, comment packets (Vorbis/OpusTags) carry
# the same keys, and bytes after the last complete page are
# trailing payload. Census PRESENCE ONLY: comment values, vendor
# strings, catalog/ISRC and serial numbers are never echoed.
# Strip: FLAC keeps STREAMINFO/SEEKTABLE (seek offsets are from
# the first frame, so dropping earlier blocks is safe) + frames
# verbatim; Ogg empties comment packets and re-pages (Ogg CRC
# recomputed, per-packet granules preserved, chain links kept --
# deleting a link deletes audio, that is the caller's call).
_FLAC_BLOCKS = {0: "streaminfo", 1: "padding", 2: "application",
                3: "seektable", 4: "vorbis_comment", 5: "cuesheet",
                6: "picture"}
_SENSITIVE_KEYS = {"LOCATION", "CONTACT", "GPS", "GPS_LOCATION",
                   "COORDINATES", "ADDRESS", "PHONE", "EMAIL"}
_OGG_CRC_TABLE = []
for _i in range(256):
    _r = _i << 24
    for _ in range(8):
        _r = ((_r << 1) ^ 0x04C11DB7) & 0xFFFFFFFF \
            if _r & 0x80000000 else (_r << 1) & 0xFFFFFFFF
    _OGG_CRC_TABLE.append(_r)


def _ogg_crc(data):
    crc = 0
    for b in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ \
            _OGG_CRC_TABLE[((crc >> 24) ^ b) & 0xFF]
    return crc


def _vorbis_keys(buf):
    """(keys, vendor_present) from a Vorbis comment body.

    Lengths are little-endian u32 and attacker-controlled: every
    step is bounds-checked against the buffer, counts capped,
    keys sanitised to printable ASCII before the '='. Values are
    never returned.
    """
    keys, at = [], 0

    def take(n):
        nonlocal at
        if n < 0 or at + n > len(buf):
            raise ValueError("overrun")
        out = buf[at:at + n]
        at += n
        return out

    try:
        vendor_len = struct.unpack("<I", take(4))[0]
        vendor = take(vendor_len)
        count = struct.unpack("<I", take(4))[0]
        for _ in range(min(count, 256)):
            entry_len = struct.unpack("<I", take(4))[0]
            entry = take(entry_len)
            key = entry.split(b"=", 1)[0][:64]
            if key and all(32 < c < 127 for c in key):
                keys.append(key.decode("ascii").upper())
    except (ValueError, struct.error):
        return keys, False
    return keys, bool(vendor)


def _comment_leaks(keys, leaks):
    """Rank comment keys; returns leak_rank contribution."""
    if not keys:
        return 0
    leaks.append("vorbis_comment_keys")
    rank = 2
    if _SENSITIVE_KEYS & set(keys):
        leaks.append("sensitive_comment_key")
        rank = 3
    if "METADATA_BLOCK_PICTURE" in keys:
        leaks.append("embedded_picture_in_comment")
        rank = max(rank, 3)
    return rank


def _flac_blocks(f, size_bytes):
    """(blocks, frames_at, truncated); block=(type, at, length)."""
    blocks, at, truncated = [], 4, False
    while at + 4 <= size_bytes and len(blocks) < 128:
        f.seek(at)
        hdr = f.read(4)
        last, btype = hdr[0] & 0x80, hdr[0] & 0x7F
        blen = int.from_bytes(hdr[1:4], "big")
        if at + 4 + blen > size_bytes:
            truncated = True
            blocks.append((btype, at, blen))
            return blocks, size_bytes, truncated
        blocks.append((btype, at, blen))
        at += 4 + blen
        if last:
            return blocks, at, truncated
    return blocks, at, True        # no last-block bit seen


def _flac_container(path, size_bytes):
    leaks, census, leak_rank = [], {}, 0
    extra = {}
    with open(path, "rb") as f:
        blocks, frames_at, truncated = _flac_blocks(f, size_bytes)
        census["blocks"] = [
            {"type": _FLAC_BLOCKS.get(t, f"reserved_{t}"),
             "bytes": n} for t, _at, n in blocks]
        census["frames_bytes"] = max(size_bytes - frames_at, 0)
        meta_bytes = frames_at
        if not blocks or blocks[0][0] != 0:
            leaks.append("streaminfo_not_first")
            leak_rank = max(leak_rank, 3)
            truncated = True
        for btype, at, blen in blocks:
            f.seek(at + 4)
            if btype == 0 and blen >= 34:
                raw = f.read(34)
                rate = int.from_bytes(raw[10:13], "big") >> 4
                channels = ((raw[12] >> 1) & 0x7) + 1
                bps = (((raw[12] & 1) << 4) | (raw[13] >> 4)) + 1
                total = int.from_bytes(
                    bytes([raw[13] & 0x0F]) + raw[14:18], "big")
                extra.update(sample_rate=rate or None,
                             channels=channels, bits_per_sample=bps)
                if rate and total:
                    extra["duration_seconds"] = round(total / rate, 3)
                census["streaminfo_md5_zero"] = raw[18:34] == b"\x00" * 16
            elif btype == 1:
                probe = f.read(min(blen, 65536))
                census["padding_bytes"] = census.get(
                    "padding_bytes", 0) + blen
                if any(probe):
                    leaks.append("nonzero_padding_block")
                    leak_rank = max(leak_rank, 3)
            elif btype == 2 and blen >= 4:
                app_id = f.read(4)
                census.setdefault("application_ids", []).append(
                    app_id.decode("latin1")
                    if all(32 <= c < 127 for c in app_id) else "binary")
                leaks.append("application_block")
                leak_rank = max(leak_rank,
                                3 if blen >= 1024 else 2)
            elif btype == 4:
                keys, vendor = _vorbis_keys(f.read(min(blen, 1 << 20)))
                census["comment_keys"] = keys
                census["comment_vendor_present"] = vendor
                leak_rank = max(leak_rank,
                                _comment_leaks(keys, leaks))
            elif btype == 5:
                census["cuesheet"] = True
                leaks.append("cuesheet_catalog_isrc")
                leak_rank = max(leak_rank, 2)
            elif btype == 6 and blen >= 8:
                raw = f.read(min(blen, 4096))
                mime_len = struct.unpack(">I", raw[4:8])[0]
                mime = raw[8:8 + min(mime_len, 64)]
                census.setdefault("picture_mimes", []).append(
                    mime.decode("latin1")
                    if all(32 <= c < 127 for c in mime) else "binary")
                leaks.append("picture_block")
                leak_rank = max(leak_rank, 2)
            elif btype == 127:
                leaks.append("invalid_block_type_127")
                leak_rank = max(leak_rank, 3)
            elif btype not in _FLAC_BLOCKS:
                leaks.append(f"reserved_block_{btype}")
                leak_rank = max(leak_rank, 2)
        census["metadata_bytes"] = meta_bytes
        if meta_bytes >= 1024 and size_bytes \
                and meta_bytes / size_bytes >= 0.5:
            leaks.append("metadata_majority_of_file")
            leak_rank = max(leak_rank, 3)
    return {**extra, "logical_end": None, "trailing_bytes": None,
            "trailing_share": None, "trailing_magic": None,
            "trailing_rank": 0,
            "metadata_leaks": sorted(set(leaks)),
            "metadata_census": census,
            "metadata_leak_rank": leak_rank,
            "container_truncated": truncated,
            "share_gate": _gate(leak_rank, 0),
            "container_basis": "FLAC metadata-block walk; frame "
            "logical end not determinable without frame decode, "
            "trailing bytes unmeasured; presence-only census"}


def _ogg_pages(f, size_bytes):
    """(pages, trailing_at); page=dict with header fields + body_at.

    Structural page walk only: capture pattern, segment table
    lacing sums to body length. A page whose declared body runs
    past EOF ends the walk (truncated); bytes that do not start
    a page are trailing.
    """
    pages, at = [], 0
    while at + 27 <= size_bytes and len(pages) < 100000:
        f.seek(at)
        hdr = f.read(27)
        if hdr[:4] != b"OggS":
            break
        nseg = hdr[26]
        if at + 27 + nseg > size_bytes:
            break
        segs = f.read(nseg)
        body_len = sum(segs)
        end = at + 27 + nseg + body_len
        if end > size_bytes:
            pages.append({"at": at, "truncated": True})
            return pages, size_bytes
        pages.append({
            "at": at, "version": hdr[4], "header_type": hdr[5],
            "granule": struct.unpack("<q", hdr[6:14])[0],
            "serial": struct.unpack("<I", hdr[14:18])[0],
            "seq": struct.unpack("<I", hdr[18:22])[0],
            "crc": struct.unpack("<I", hdr[22:26])[0],
            "segs": segs, "body_at": at + 27 + nseg,
            "body_len": body_len, "end": end, "truncated": False})
        at = end
    return pages, at


def _ogg_streams(path, size_bytes):
    """Logical streams in first-appearance order, packets assembled.

    Returns (streams, pages, trailing_at); stream = {serial, link,
    codec, packets:[(bytes, granule_at_completion)], eos}.
    A BOS for a serial already ended, or after every live stream
    ended, starts a new chain link.
    """
    streams, by_serial, link = [], {}, 0
    with open(path, "rb") as f:
        pages, trailing_at = _ogg_pages(f, size_bytes)
        pending = {}               # serial -> bytearray packet
        for page in pages:
            if page["truncated"]:
                break
            serial, htype = page["serial"], page["header_type"]
            if htype & 0x02 or serial not in by_serial \
                    or by_serial[serial]["eos"]:
                if streams and all(s["eos"] for s in streams) \
                        and htype & 0x02:
                    link += 1
                stream = {"serial": serial, "link": link,
                          "codec": None, "packets": [],
                          "eos": False, "seq_gaps": 0,
                          "crc_mismatches": 0, "last_seq": None}
                streams.append(stream)
                by_serial[serial] = stream
                pending[serial] = bytearray()
            stream = by_serial[serial]
            if stream["last_seq"] is not None \
                    and page["seq"] != stream["last_seq"] + 1:
                stream["seq_gaps"] += 1
            stream["last_seq"] = page["seq"]
            f.seek(page["at"])
            raw = bytearray(f.read(page["end"] - page["at"]))
            stored = struct.unpack("<I", raw[22:26])[0]
            raw[22:26] = b"\x00" * 4
            if _ogg_crc(bytes(raw)) != stored:
                stream["crc_mismatches"] += 1
            body = bytes(raw[27 + len(page["segs"]):])
            at = 0
            for seg in page["segs"]:
                pending[serial] += body[at:at + seg]
                at += seg
                if seg < 255:
                    stream["packets"].append(
                        (bytes(pending[serial]), page["granule"]))
                    pending[serial] = bytearray()
            if htype & 0x04:
                stream["eos"] = True
    for stream in streams:
        if stream["packets"]:
            head = stream["packets"][0][0]
            stream["codec"] = (
                "vorbis" if head.startswith(b"\x01vorbis") else
                "opus" if head.startswith(b"OpusHead") else
                "flac" if head.startswith(b"\x7fFLAC") else
                "theora" if head.startswith(b"\x80theora") else
                "speex" if head.startswith(b"Speex   ") else
                "skeleton" if head.startswith(b"fishead") else
                "unknown")
    return streams, pages, trailing_at


def _comment_packet(packet):
    """('vorbis'|'opus'|'flac', keys) or (None, []) for a packet."""
    if packet.startswith(b"\x03vorbis"):
        keys, _v = _vorbis_keys(packet[7:])
        return "vorbis", keys
    if packet.startswith(b"OpusTags"):
        keys, _v = _vorbis_keys(packet[8:])
        return "opus", keys
    if len(packet) >= 4 and (packet[0] & 0x7F) == 4 \
            and int.from_bytes(packet[1:4], "big") == len(packet) - 4:
        keys, _v = _vorbis_keys(packet[4:])
        return "flac", keys
    return None, []


def _is_metadata_packet(stream, packet):
    if _comment_packet(packet)[0]:
        return True
    return stream.get("codec") == "flac" and len(packet) >= 4 \
        and (packet[0] & 0x7F) in (1, 4) \
        and int.from_bytes(packet[1:4], "big") == len(packet) - 4


def _ogg_container(path, size_bytes):
    leaks, census, leak_rank = [], {}, 0
    streams, pages, trailing_at = _ogg_streams(path, size_bytes)
    truncated = any(p["truncated"] for p in pages) or not pages
    census["pages"] = len([p for p in pages if not p["truncated"]])
    census["streams"] = len(streams)
    census["codecs"] = [s["codec"] for s in streams]
    census["chain_links"] = (max((s["link"] for s in streams),
                                 default=0) + 1) if streams else 0
    census["seq_gaps"] = sum(s["seq_gaps"] for s in streams)
    census["crc_mismatches"] = sum(
        s["crc_mismatches"] for s in streams)
    if census["chain_links"] > 1:
        leaks.append("chained_stream_extra_link")
        leak_rank = max(leak_rank, 3)
    if census["seq_gaps"]:
        leaks.append("page_sequence_gap")
        leak_rank = max(leak_rank, 2)
    if census["crc_mismatches"]:
        leaks.append("page_crc_mismatch")
        leak_rank = max(leak_rank, 2)
    if streams and not all(s["eos"] for s in streams):
        census["eos_missing"] = True
    extra = {}
    for stream in streams:
        for packet, _g in stream["packets"][:4]:
            kind, keys = _comment_packet(packet)
            if kind:
                census.setdefault("comment_keys", []).extend(keys)
                leak_rank = max(leak_rank,
                                _comment_leaks(keys, leaks))
        if stream["packets"] and not extra:
            head = stream["packets"][0][0]
            if stream["codec"] == "opus" and len(head) >= 10:
                extra = {"channels": head[9], "sample_rate": 48000}
            elif stream["codec"] == "vorbis" and len(head) >= 16:
                extra = {"channels": head[11],
                         "sample_rate": struct.unpack(
                             "<I", head[12:16])[0] or None}
    trailing = size_bytes - trailing_at
    trailing_rank, trailing_magic = 0, None
    if trailing > 0 and not truncated:
        with open(path, "rb") as f:
            f.seek(trailing_at)
            trailing_magic, trailing_rank = _magic_rank(f.read(512))
        if trailing_rank == 2 and trailing >= 1024 \
                and trailing / size_bytes >= 0.5:
            trailing_rank = 3
            trailing_magic += "_majority_of_file"
    return {**extra, "logical_end": trailing_at,
            "trailing_bytes": trailing,
            "trailing_share": round(trailing / size_bytes, 4)
            if size_bytes else 0,
            "trailing_magic": trailing_magic,
            "trailing_rank": trailing_rank,
            "metadata_leaks": sorted(set(leaks)),
            "metadata_census": census,
            "metadata_leak_rank": leak_rank,
            "container_truncated": truncated,
            "share_gate": _gate(leak_rank, trailing_rank),
            "container_basis": "Ogg page walk + packet assembly; "
            "comment keys presence-only, values/serials never "
            "echoed; chain links counted"}


def _ogg_page(serial, seq, granule, header_type, segs, body):
    hdr = bytearray(b"OggS\x00") + bytes([header_type]) \
        + struct.pack("<q", granule) + struct.pack("<I", serial) \
        + struct.pack("<I", seq) + b"\x00" * 4 \
        + bytes([len(segs)]) + bytes(segs)
    page = bytes(hdr) + body
    crc = _ogg_crc(page)
    return page[:22] + struct.pack("<I", crc) + page[26:]


def _repage_stream(stream):
    """Rebuild one logical stream's pages from its packets.

    First packet alone on the BOS page (identification header
    rule), then packets packed by lacing; a packet ending on a
    page sets that page's granule, pages where nothing ends get
    granule -1. EOS on the final page.
    """
    packets = stream["packets"]
    pages, seq = [], 0
    # segment stream: (segment_bytes, ends_packet, granule)
    seg_stream = []
    for packet, granule in packets:
        at = 0
        while True:
            take = min(255, len(packet) - at)
            at += take
            ends = take < 255
            seg_stream.append((packet[at - take:at], ends,
                               granule if ends else None))
            if ends:
                break
    # first packet alone: its segments first
    first_segs = 0
    if packets:
        n = len(packets[0][0])
        first_segs = n // 255 + 1
    groups = [seg_stream[:first_segs]] if first_segs else []
    rest = seg_stream[first_segs:]
    while rest:
        groups.append(rest[:255])
        rest = rest[255:]
    continued = False
    for i, group in enumerate(groups):
        if not group:
            continue
        segs = [len(s[0]) for s in group]
        body = b"".join(s[0] for s in group)
        ended = [s[2] for s in group if s[1]]
        granule = ended[-1] if ended else -1
        htype = (0x01 if continued else 0) \
            | (0x02 if i == 0 else 0) \
            | (0x04 if i == len(groups) - 1 else 0)
        pages.append(_ogg_page(stream["serial"], seq, granule,
                               htype, segs, body))
        seq += 1
        continued = not group[-1][1]
    return b"".join(pages)
