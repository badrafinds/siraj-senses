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
            if facts["format"] == "mp3":
                facts.update(_mp3_container(path, size_bytes))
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
    MP3: drop ID3v2/ID3v1/APE tags, MPEG frames verbatim. Payload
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
    if fmt not in ("wav", "mp3"):
        raise ValueError(f"cannot strip {fmt or 'unknown'} audio "
                         "losslessly here; WAV/MP3 only, nothing "
                         "written")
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
        else:
            payload_after = _hash_range(f, 0, out_size)
    identical = payload_before == payload_after
    if before.get("trailing_bytes") and fmt == "wav":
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
                before.get("trailing_bytes") or 0 if fmt == "wav"
                else 0,
            "payload_sha256_before": payload_before,
            "payload_sha256_after": payload_after,
            "payload_identical": identical,
            "share_gate_before": before.get("share_gate"),
            "share_gate_after": after.get("share_gate"),
            "verdict": verdict,
            "boundary": "container strip only: sample-hidden data "
            "(LSB stego in PCM, audio watermark) is not removed"}
