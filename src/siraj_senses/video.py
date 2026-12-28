"""Zero-model video container facts + lossless MP4/MOV stripper.

A video is a container too. Players decode the tracks a moov (MP4/
MOV) or Segment (WebM/Matroska) index describes and skip the rest,
so GPS atoms (©xyz / loci / com.apple.quicktime.location.ISO6709),
device make/model/software keys, a Live-Photo content identifier,
encoder strings, unknown vendor uuid boxes, nonzero free/skip
padding, Matroska attachments (whole files no player shows),
hidden chapters and bytes appended after the last box all travel
invisibly when an agent re-shares the original. Worse, a timed
telemetry TRACK (GoPro gpmd/GPMF ~18 Hz GPS, DJI djmd/dbgi
protobuf flight log, Google camm) is not a tag at all: tag
clearing and box stripping both leave the per-second position
track in place, so handler+codec are censused per track and the
stripper warns instead of calling such output clean. And the
container is not the whole recording: a same-stem sidecar beside
it (DJI .SRT per-second GPS flight log -- first point is usually
the home/takeoff point -- GPX/KML track, .THM thumbnail carrying
its own EXIF, GoPro .LRV / DJI .LRF proxy clip, separate .M4A
audio) travels whenever the folder or zip is shared, however
clean the video itself is, so sidecars are censused by extension
+ presence-only content sniff (telemetry keywords, never values).
Census here is
PRESENCE ONLY: coordinate strings, tag values, attachment names
and chapter titles are never echoed. Structural walk only, capped;
mdat/Cluster payload is never decoded, so frame/sample-hidden data
(LSB stego, watermarks, subtitle text) is named as a boundary,
never claimed absent.

The stripper is the fix beside the gate for MP4/MOV: drop
udta/meta/uuid/free/skip, zero the structural creation times, and
-- the part naive box deletion breaks -- rewrite every stco/co64
chunk offset by the bytes removed before it, so samples still land
where moov says. mdat payload is copied verbatim and SHA-256
proven. C2PA provenance uuid is kept by default (blanket
stripping silently ends the credential chain). Fragmented files
(moof/sidx: trun data-offsets and segment indexes would need the
same surgery) and EBML (SeekHead/Cues carry absolute offsets) are
refused honestly instead of corrupted quietly.
"""
import hashlib
import os
import struct

from .audio import _gate, _magic_rank

_CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl",
               b"edts", b"dinf", b"udta", b"mvex", b"moof", b"traf"}
_KNOWN_TOP = {b"ftyp", b"styp", b"moov", b"mdat", b"free", b"skip",
              b"wide", b"pnot", b"uuid", b"moof", b"mfra", b"sidx",
              b"ssix", b"prft", b"emsg"}
# ilst/udta item types -> (leak name, rank). © is 0xA9 in latin1.
_ITEM_LEAKS = {
    b"\xa9xyz": ("gps_location_atom", 4),
    b"loci": ("gps_location_atom", 4),
    b"\xa9too": ("encoder_string", 2),
    b"\xa9nam": ("title_tag", 2), b"\xa9cmt": ("comment_tag", 2),
    b"\xa9day": ("creation_date_tag", 2),
    b"\xa9ART": ("artist_tag", 2), b"aART": ("artist_tag", 2),
    b"\xa9wrt": ("composer_tag", 2), b"\xa9cpy": ("copyright_tag", 2),
    b"desc": ("description_tag", 2), b"ldes": ("description_tag", 2),
    b"covr": ("cover_art", 2), b"chpl": ("chapter_list", 2),
    b"XMP_": ("xmp_packet", 2), b"c2pa": ("c2pa_provenance", 0),
}
_KNOWN_BOXES = _KNOWN_TOP | _CONTAINERS | {
    b"mvhd", b"tkhd", b"mdhd", b"hdlr", b"stsd", b"stco", b"co64",
    b"meta", b"keys", b"ilst", b"data", b"stts", b"stsz", b"stsc",
    b"stss", b"ctts", b"elst", b"vmhd", b"smhd", b"nmhd", b"dref",
    b"url ", b"urn ", b"mfhd", b"tfhd", b"trun", b"trex", b"mehd",
    b"mvex", b"pssh", b"sinf", b"schm", b"tenc", b"colr", b"pasp",
    b"btrt", b"avcC", b"hvcC", b"esds", b"mp4a", b"avc1", b"hev1",
    b"hvc1", b"mp4v", b"text", b"tx3g", b"wvtt", b"sbtl"}
_KEY_LEAKS = (  # Apple keys/ilst names: key names only, never values
    ("location", "gps_location_key", 4),
    ("content.identifier", "content_identifier_key", 3),
    ("serial", "device_serial_key", 3),
    ("make", "device_make_key", 2), ("model", "device_model_key", 2),
    ("software", "device_software_key", 2),
    ("creationdate", "creation_date_key", 2),
    ("encoder", "encoder_key", 2), ("author", "author_key", 2),
    ("title", "title_key", 2), ("comment", "comment_key", 2),
    ("description", "description_key", 2),
    ("copyright", "copyright_key", 2),
)
# Timed-track codecs: a track, not a tag -- tag/box stripping
# leaves it behind. codec -> (leak, rank, family)
_TRACK_CODECS = {
    "gpmd": ("telemetry_gps_track", 4, "gopro_gpmf"),
    "djmd": ("telemetry_gps_track", 4, "dji_timed_metadata"),
    "dbgi": ("telemetry_gps_track", 4, "dji_timed_metadata"),
    "camm": ("telemetry_gps_track", 4, "google_camm"),
    "tmcd": ("timecode_track", 2, "timecode"),
    "tx3g": ("subtitle_text_track", 2, "subtitle"),
    "text": ("subtitle_text_track", 2, "subtitle"),
    "wvtt": ("subtitle_text_track", 2, "subtitle"),
    "stpp": ("subtitle_text_track", 2, "subtitle"),
}
_TAG_LEAKS = {  # Matroska SimpleTag names (keys only, never values)
    "LOCATION": ("gps_location_tag", 4),
    "GPS": ("gps_location_tag", 4),
    "ARTIST": ("artist_tag", 2), "AUTHOR": ("author_tag", 2),
    "DIRECTOR": ("director_tag", 2), "ENCODED_BY": ("encoder_tag", 2),
    "ENCODER": ("encoder_tag", 2), "COPYRIGHT": ("copyright_tag", 2),
    "OWNER": ("owner_tag", 2), "TITLE": ("title_tag", 2),
    "COMMENT": ("comment_tag", 2),
    "DATE_RECORDED": ("creation_date_tag", 2),
    "CREATION_TIME": ("creation_date_tag", 2),
}


def _leak(leaks, name, rank):
    if rank > 0 and name not in leaks:
        leaks[name] = rank


def _read(f, at, n):
    f.seek(at)
    return f.read(n)


def _boxes(f, start, end, depth=0):
    """[(type, at, size, header)] structural walk; size 0 = to EOF."""
    out, at = [], start
    while at + 8 <= end and len(out) < 512:
        hdr = _read(f, at, 16)
        if len(hdr) < 8:
            break
        size, typ = struct.unpack(">I", hdr[:4])[0], hdr[4:8]
        header = 8
        if size == 1:
            if len(hdr) < 16:
                break
            size, header = struct.unpack(">Q", hdr[8:16])[0], 16
        elif size == 0:
            size = end - at
        if size < header or at + size > end:
            # A plausible box type overrunning the file is a
            # truncated box; implausible bytes are trailing payload
            # after the logical end (appended archive/program).
            if typ in _KNOWN_BOXES:
                out.append((typ, at, size, header, True))
                return out, at, True
            return out, at, False
        out.append((typ, at, size, header, False))
        at += size
    return out, at, False


def _nonzero(f, at, n):
    """Any nonzero byte in a padding span, streamed, capped scan."""
    done = 0
    while done < n:
        chunk = _read(f, at + done, min(1 << 20, n - done))
        if not chunk:
            break
        if chunk.strip(b"\x00"):
            return True
        done += len(chunk)
    return False


def _times(f, at, size, header):
    """(creation, modification) from mvhd/tkhd/mdhd, or (0, 0)."""
    body = _read(f, at + header, min(size - header, 32))
    if len(body) < 12:
        return 0, 0
    if body[0] == 1 and len(body) >= 20:
        return struct.unpack(">QQ", body[4:20])
    return struct.unpack(">II", body[4:12])


def _mp4_walk(f, boxes, size_bytes, leaks, census, depth=0, path=b""):
    for typ, at, size, header, bad in boxes:
        if bad:
            census["truncated_box"] = typ.decode("latin1")
            continue
        here = path + b"/" + typ if path else typ
        if typ in (b"free", b"skip", b"wide"):
            if size > header and _nonzero(f, at + header,
                                           size - header):
                _leak(leaks, "nonzero_padding_box", 3)
            continue
        if typ == b"uuid":
            head = _read(f, at + header, min(size - header, 80))
            if b"c2pa" in head.lower():
                census["c2pa_provenance"] = True
            elif b"<x:xmpmeta" in head or b"<?xpacket" in head:
                _leak(leaks, "xmp_packet", 2)
            else:
                _leak(leaks, "unknown_uuid_box", 3)
            continue
        if typ in _ITEM_LEAKS and depth >= 1:
            name, rank = _ITEM_LEAKS[typ]
            if rank:
                _leak(leaks, name, rank)
            else:
                census["c2pa_provenance"] = True
            continue
        if typ == b"keys":
            _apple_keys(f, at, size, header, leaks, census)
            continue
        if typ == b"mvhd":
            body = _read(f, at + header, min(size - header, 32))
            if len(body) >= 20:
                ver = body[0]
                if ver == 1 and len(body) >= 32:
                    scale, dur = struct.unpack(">IQ", body[20:32])
                else:
                    scale, dur = struct.unpack(">II", body[12:20])
                if scale:
                    census["duration_seconds"] = round(dur / scale, 3)
            if any(_times(f, at, size, header)):
                _leak(leaks, "structural_creation_time", 2)
            continue
        if typ == b"hdlr":
            body = _read(f, at + header, min(size - header, 88))
            if len(body) >= 12:
                handler = body[8:12].decode("latin1")
                census.setdefault("track_handlers", []).append(handler)
                census["_cur_handler"] = handler
                # Handler NAME (e.g. "GoPro MET") is classified,
                # never echoed: a vendor telemetry name ranks even
                # when the codec fourcc is generic.
                name = body[24:].lower() if len(body) > 24 else b""
                if b"gopro" in name or b"dji" in name:
                    _leak(leaks, "telemetry_gps_track", 4)
                    census.setdefault("timed_tracks", []).append(
                        {"handler": handler, "codec": None,
                         "family": "vendor_telemetry_name"})
                if handler in ("text", "sbtl", "subt"):
                    _leak(leaks, "subtitle_text_track", 2)
                elif handler == "meta":
                    _leak(leaks, "timed_metadata_track", 3)
            continue
        if typ == b"stsd":
            body = _read(f, at + header, min(size - header, 16))
            if len(body) >= 16:
                codec = body[12:16].decode("latin1")
                census.setdefault("codecs", []).append(codec)
                hit = _TRACK_CODECS.get(codec)
                if hit:
                    leak, rank, family = hit
                    _leak(leaks, leak, rank)
                    census.setdefault("timed_tracks", []).append(
                        {"handler": census.get("_cur_handler"),
                         "codec": codec, "family": family})
                census.pop("_cur_handler", None)
            continue
        if typ == b"tkhd":
            body = _read(f, at + header, min(size - header, 92))
            if len(body) >= 8:
                w, h = struct.unpack(">II", body[-8:])
                if w or h:
                    census.setdefault("track_dimensions", []).append(
                        [w >> 16, h >> 16])
            continue
        if typ == b"meta" or typ in _CONTAINERS or typ == b"ilst":
            inner = at + header + (4 if typ == b"meta" else 0)
            if typ == b"udta":
                _leak(leaks, "user_data_box", 2)
            if typ == b"trak":
                census["tracks"] = census.get("tracks", 0) + 1
            if depth < 8:
                kids, _end, _bad = _boxes(f, inner, at + size)
                _mp4_walk(f, kids, size_bytes, leaks, census,
                          depth + 1, here)


def _apple_keys(f, at, size, header, leaks, census):
    """moov/meta/keys: count + classify key NAMES; values live in
    ilst and are never read."""
    body = _read(f, at + header, min(size - header, 65536))
    if len(body) < 8:
        return
    count = struct.unpack(">I", body[4:8])[0]
    census["apple_metadata_keys"] = count
    names, pos = [], 8
    for _ in range(min(count, 128)):
        if pos + 8 > len(body):
            break
        ksize = struct.unpack(">I", body[pos:pos + 4])[0]
        if ksize < 8 or pos + ksize > len(body):
            break
        names.append(body[pos + 8:pos + ksize]
                     .decode("utf-8", "replace").lower())
        pos += ksize
    for name in names:
        for needle, leak, rank in _KEY_LEAKS:
            if needle in name:
                _leak(leaks, leak, rank)
                break
        else:
            _leak(leaks, "custom_metadata_key", 2)


def _mp4_facts(path, size_bytes):
    leaks, census = {}, {}
    with open(path, "rb") as f:
        boxes, logical_end, truncated = _boxes(f, 0, size_bytes)
        census["top_level_boxes"] = [
            {"type": t.decode("latin1"), "bytes": s}
            for t, _a, s, _h, _b in boxes]
        types = [t for t, *_ in boxes]
        census["faststart"] = (b"moov" in types and b"mdat" in types
                               and types.index(b"moov")
                               < types.index(b"mdat"))
        census["fragmented"] = b"moof" in types
        if b"ftyp" in types or b"styp" in types:
            t, at, size, header, _b = boxes[types.index(
                b"ftyp" if b"ftyp" in types else b"styp")]
            brands = _read(f, at + header, min(size - header, 64))
            census["major_brand"] = brands[:4].decode("latin1")
            census["compatible_brands"] = [
                brands[i:i + 4].decode("latin1")
                for i in range(8, len(brands) - 3, 4)]
        for typ, *_ in boxes:
            if typ not in _KNOWN_TOP:
                _leak(leaks, "unknown_top_level_box", 3)
        _mp4_walk(f, boxes, size_bytes, leaks, census)
        census.pop("_cur_handler", None)
        trailing = size_bytes - logical_end
        trailing_rank, trailing_kind = 0, None
        if trailing > 0 and not truncated:
            head = _read(f, logical_end, min(trailing, 64))
            trailing_kind, trailing_rank = _magic_rank(head)
            if trailing > size_bytes // 2:
                trailing_rank = max(trailing_rank, 3)
        fmt = "mov" if census.get("major_brand", "").strip() == "qt" \
            else "mp4"
    return fmt, census, leaks, trailing, trailing_kind, trailing_rank, \
        truncated


# --- EBML (WebM / Matroska) -------------------------------------------
_EBML_IDS = {
    0x1A45DFA3: "ebml", 0x18538067: "segment", 0x114D9B74: "seek_head",
    0x1549A966: "info", 0x1654AE6B: "tracks", 0x1F43B675: "cluster",
    0x1C53BB6B: "cues", 0x1941A469: "attachments",
    0x1043A770: "chapters", 0x1254C367: "tags", 0xEC: "void",
    0xBF: "crc32", 0x4282: "doc_type", 0x4461: "date_utc",
    0x7BA9: "title", 0x4D80: "muxing_app", 0x5741: "writing_app",
    0x4489: "duration", 0x2AD7B1: "timestamp_scale",
    0xAE: "track_entry", 0x83: "track_type", 0x86: "codec_id",
    0x536E: "track_name", 0x22B59C: "language", 0xE0: "video",
    0xB0: "pixel_width", 0xBA: "pixel_height",
    0x61A7: "attached_file", 0x466E: "file_name",
    0x4660: "file_mime_type", 0x465C: "file_data",
    0x467E: "file_description", 0x45B9: "edition_entry",
    0xB6: "chapter_atom", 0x98: "chapter_flag_hidden",
    0x7373: "tag", 0x67C8: "simple_tag", 0x45A3: "tag_name",
}
_EBML_MASTER = {"ebml", "segment", "info", "tracks", "track_entry",
                "video", "attachments", "attached_file", "chapters",
                "edition_entry", "chapter_atom", "tags", "tag",
                "simple_tag", "seek_head"}


def _ebml_head(f, at, end):
    """(id, body_at, size|None-unknown, next_at) or None."""
    raw = _read(f, at, min(12, end - at))
    if not raw or raw[0] == 0:
        return None
    id_len = 1
    while id_len <= 4 and not raw[0] & (0x80 >> (id_len - 1)):
        id_len += 1
    if id_len > 4 or len(raw) < id_len + 1:
        return None
    eid = int.from_bytes(raw[:id_len], "big")
    first = raw[id_len]
    if first == 0:
        return None
    size_len = 1
    while size_len <= 8 and not first & (0x80 >> (size_len - 1)):
        size_len += 1
    if size_len > 8 or len(raw) < id_len + size_len:
        return None
    value = int.from_bytes(raw[id_len:id_len + size_len], "big") \
        & ((1 << (7 * size_len)) - 1)
    unknown = value == (1 << (7 * size_len)) - 1
    body = at + id_len + size_len
    return eid, body, None if unknown else value, \
        end if unknown else body + value


def _ebml_walk(f, start, end, leaks, census, depth=0):
    at, seen = start, 0
    while at < end and seen < 512:
        head = _ebml_head(f, at, end)
        if head is None:
            census["ebml_unparseable_at"] = at
            return at
        eid, body, size, nxt = head
        name = _EBML_IDS.get(eid)
        seen += 1
        if nxt > end:
            census["truncated_element"] = name or hex(eid)
            return at
        if name == "void":
            if size and _nonzero(f, body, size):
                _leak(leaks, "nonzero_void_element", 3)
        elif name == "doc_type":
            census["doc_type"] = _read(f, body, min(size or 0, 32)) \
                .decode("ascii", "replace")
        elif name in ("muxing_app", "writing_app"):
            _leak(leaks, name + "_fingerprint", 2)
        elif name == "date_utc":
            _leak(leaks, "structural_creation_time", 2)
        elif name == "title":
            _leak(leaks, "title_tag", 2)
        elif name == "track_name":
            _leak(leaks, "track_name", 2)
        elif name == "codec_id":
            codec = _read(f, body, min(size or 0, 32)) \
                .decode("ascii", "replace")
            census.setdefault("codecs", []).append(codec)
            if codec.startswith("S_"):  # Matroska subtitle family
                _leak(leaks, "subtitle_text_track", 2)
                census.setdefault("timed_tracks", []).append(
                    {"handler": "matroska", "codec": codec,
                     "family": "subtitle"})
        elif name == "track_type":
            ttype = int.from_bytes(_read(f, body, size or 0), "big") \
                if size else 0
            census.setdefault("track_types", []).append(ttype)
            if ttype == 17:  # subtitle: DJI-style GPS captions ride here
                _leak(leaks, "subtitle_text_track", 2)
        elif name in ("pixel_width", "pixel_height"):
            census[name] = int.from_bytes(
                _read(f, body, size or 0), "big") if size else 0
        elif name == "file_mime_type":
            mime = _read(f, body, min(size or 0, 64)) \
                .decode("ascii", "replace")
            census.setdefault("attachment_mime_types", []).append(mime)
            if "font" in mime:
                _leak(leaks, "font_attachment", 2)
            else:
                _leak(leaks, "embedded_file_attachment", 3)
        elif name == "file_name":
            census["attachment_names_present"] = \
                census.get("attachment_names_present", 0) + 1
        elif name == "file_description":
            _leak(leaks, "attachment_description", 2)
        elif name == "chapter_flag_hidden":
            if size and _read(f, body, 1) not in (b"", b"\x00"):
                _leak(leaks, "hidden_chapter", 3)
        elif name == "tag_name":
            tag = _read(f, body, min(size or 0, 64)) \
                .decode("utf-8", "replace").strip().upper()
            census.setdefault("tag_keys", [])
            if tag and tag not in census["tag_keys"]:
                census["tag_keys"].append(tag)
            leak = _TAG_LEAKS.get(tag)
            if leak:
                _leak(leaks, leak[0], leak[1])
            elif tag:
                _leak(leaks, "custom_tag", 2)
        elif name == "cluster":
            census["clusters"] = census.get("clusters", 0) + 1
        elif name is None and depth <= 1:
            _leak(leaks, "unknown_ebml_element", 2)
        if name in _EBML_MASTER and depth < 8:
            if name == "track_entry":
                census["tracks"] = census.get("tracks", 0) + 1
            if name == "chapters":
                _leak(leaks, "chapter_list", 2)
            _ebml_walk(f, body, nxt, leaks, census, depth + 1)
        at = nxt
        if size is None and name != "segment":
            break
    return at


def _ebml_facts(path, size_bytes):
    leaks, census = {}, {}
    with open(path, "rb") as f:
        logical_end = _ebml_walk(f, 0, size_bytes, leaks, census)
        trailing = max(0, size_bytes - logical_end)
        trailing_rank, trailing_kind = 0, None
        if trailing > 0 and "truncated_element" not in census:
            head = _read(f, logical_end, min(trailing, 64))
            trailing_kind, trailing_rank = _magic_rank(head)
            if trailing > size_bytes // 2:
                trailing_rank = max(trailing_rank, 3)
    fmt = "webm" if census.get("doc_type") == "webm" else "mkv"
    return fmt, census, leaks, trailing, trailing_kind, trailing_rank, \
        "truncated_element" in census


_SIDECARS = {  # ext -> (kind, leak, rank); sniff may raise rank
    "srt": ("subtitle_sidecar", "subtitle_sidecar", 2),
    "vtt": ("subtitle_sidecar", "subtitle_sidecar", 2),
    "gpx": ("gps_track_sidecar", "gps_track_sidecar", 4),
    "kml": ("gps_track_sidecar", "gps_track_sidecar", 4),
    "thm": ("thumbnail_sidecar", "thumbnail_sidecar", 3),
    "lrv": ("proxy_video_sidecar", "proxy_video_sidecar", 2),
    "lrf": ("proxy_video_sidecar", "proxy_video_sidecar", 2),
    "xmp": ("xmp_sidecar", "xmp_sidecar", 3),
    "m4a": ("separate_audio_sidecar", "separate_audio_sidecar", 2),
    "wav": ("separate_audio_sidecar", "separate_audio_sidecar", 2),
}
_TELEMETRY_WORDS = (b"latitude", b"longitude", b"rel_alt",
                    b"abs_alt", b"gps", b"home_lat", b"distance")


def _sidecars(path, leaks):
    """Same-stem siblings: the recording beside the container.

    Extension + capped presence-only sniff; file names beyond the
    shared stem, coordinates and subtitle text never echoed. A
    telemetry SRT is a flight log wearing a subtitle extension:
    keyword presence raises it to rank 4. Unreadable directory =
    empty list, never a fabricated absence claim elsewhere.
    """
    folder = os.path.dirname(os.path.abspath(str(path)))
    stem = os.path.splitext(os.path.basename(str(path)))[0].lower()
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    out = []
    for name in sorted(names):
        nstem, _, ext = name.rpartition(".")
        ext = ext.lower()
        if nstem.lower() != stem or ext not in _SIDECARS:
            continue
        full = os.path.join(folder, name)
        if os.path.abspath(full) == os.path.abspath(str(path)) \
                or not os.path.isfile(full):
            continue
        kind, leak, rank = _SIDECARS[ext]
        if ext in ("srt", "vtt", "gpx", "kml", "xmp"):
            try:
                with open(full, "rb") as f:
                    head = f.read(65536).lower()
            except OSError:
                head = b""
            if ext in ("srt", "vtt") and any(
                    w in head for w in _TELEMETRY_WORDS):
                kind, leak, rank = ("telemetry_sidecar",
                                    "telemetry_gps_sidecar", 4)
            elif ext == "xmp" and b"gps" in head:
                leak, rank = "gps_xmp_sidecar", 4
        _leak(leaks, leak, rank)
        out.append({"kind": kind, "extension": ext,
                    "size_bytes": os.path.getsize(full),
                    "rank": rank})
    return out


def video_facts(path):
    """Container facts for MP4/MOV/WebM/MKV, zero models.

    Presence-only metadata-leak census (GPS/device/encoder/
    attachments/hidden chapters), structural logical end with
    trailing bytes ranked magic x size-share, one share_gate.
    Unknown formats say so; nothing is decoded or fabricated.
    """
    size_bytes = os.path.getsize(path)  # missing file raises
    with open(path, "rb") as f:
        head = f.read(16)
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    if head[:4] == bytes.fromhex("1a45dfa3"):
        fmt, census, leaks, trailing, tkind, trank, truncated = \
            _ebml_facts(path, size_bytes)
    elif len(head) >= 8 and head[4:8] in (b"ftyp", b"styp", b"moov",
                                          b"mdat", b"free", b"skip",
                                          b"wide", b"pnot"):
        fmt, census, leaks, trailing, tkind, trank, truncated = \
            _mp4_facts(path, size_bytes)
    else:
        leaks = {}
        sidecars = _sidecars(path, leaks)
        return {"format": "unknown", "size_bytes": size_bytes,
                "share_gate": "unknown_format_inspect_first",
                "sidecars": sidecars,
                "metadata_leaks": sorted(leaks,
                                         key=lambda k: -leaks[k]),
                "trailing_bytes": None,
                "boundary": "not an MP4/MOV/WebM/MKV container "
                            "by magic; nothing decoded"}
    sidecars = _sidecars(path, leaks)
    leak_rank = max(leaks.values(), default=0)
    facts = {
        "format": fmt, "size_bytes": size_bytes,
        "extension_mismatch": bool(ext) and ext not in (
            fmt, "m4v" if fmt == "mp4" else fmt,
            "matroska" if fmt == "mkv" else fmt),
        "metadata_census": census, "sidecars": sidecars,
        "metadata_leaks": sorted(leaks, key=lambda k: -leaks[k]),
        "leak_rank": leak_rank,
        "trailing_bytes": trailing, "trailing_kind": tkind,
        "trailing_rank": trank, "truncated": truncated,
        "share_gate": _gate(leak_rank, trank),
        "boundary": "container census only; frame/sample-hidden "
                    "data (LSB stego, watermark) and subtitle "
                    "text are not decoded and not claimed absent",
    }
    if facts["extension_mismatch"]:
        facts["metadata_leaks"].append("extension_mismatch")
    return facts


# --- MP4/MOV stripper ---------------------------------------------------
_DROP = {b"udta", b"meta", b"free", b"skip", b"wide"}
_ZERO_TIMES = {b"mvhd", b"tkhd", b"mdhd"}


def _mdat_hash(f, boxes):
    h = hashlib.sha256()
    for typ, at, size, header, bad in boxes:
        if typ != b"mdat" or bad:
            continue
        done = 0
        while done < size - header:
            chunk = _read(f, at + header + done,
                          min(1 << 20, size - header - done))
            if not chunk:
                break
            h.update(chunk)
            done += len(chunk)
    return h.hexdigest()


def strip_video_metadata(path, output_path, keep_provenance=True):
    """Losslessly strip MP4/MOV metadata leaks + trailing bytes.

    Drops udta/meta/uuid/free/skip (C2PA uuid kept by default),
    zeroes mvhd/tkhd/mdhd creation+modification times, rewrites
    stco/co64 chunk offsets for the bytes removed before each
    chunk, copies mdat verbatim and proves its SHA-256 identical,
    re-runs video_facts on the output. Refuses in-place, unknown,
    truncated, EBML and fragmented (moof/sidx) input -- no output
    written on refusal.
    """
    if os.path.abspath(path) == os.path.abspath(output_path):
        raise ValueError("refusing in-place strip; give a new "
                         "output_path")
    before = video_facts(path)  # missing file raises
    if before["format"] not in ("mp4", "mov"):
        raise ValueError(
            f"cannot strip {before['format']}: EBML SeekHead/Cues "
            "carry absolute offsets and unknown formats are not "
            "guessed; census only")
    if before["truncated"]:
        raise ValueError("truncated box structure; refusing")
    size_bytes = before["size_bytes"]
    with open(path, "rb") as f:
        boxes, logical_end, truncated = _boxes(f, 0, size_bytes)
        types = [t for t, *_ in boxes]
        if b"moov" not in types or b"mdat" not in types:
            raise ValueError("no moov/mdat pair; refusing")
        if b"moof" in types or b"sidx" in types:
            raise ValueError("fragmented MP4 (moof/sidx): trun "
                             "data-offsets need their own surgery; "
                             "refusing rather than corrupting")
        payload_before = _mdat_hash(f, boxes)

        removed, kept = [], []

        def is_c2pa(at, size, header):
            return b"c2pa" in _read(
                f, at + header, min(size - header, 80)).lower()

        def collect(box_list, depth):
            """Removal spans in original coordinates."""
            for typ, at, size, header, bad in box_list:
                if typ in _DROP or (typ == b"uuid" and not (
                        keep_provenance and is_c2pa(at, size, header))):
                    removed.append((at, at + size, typ))
                elif typ in _CONTAINERS or typ == b"ilst":
                    kids, _e, _b = _boxes(f, at + header, at + size)
                    collect(kids, depth + 1)

        collect(boxes, 0)
        if logical_end < size_bytes:
            removed.append((logical_end, size_bytes, b"trailing"))
        spans = sorted((a, b) for a, b, _t in removed)

        def shifted(offset):
            cut = sum(b - a for a, b in spans if b <= offset)
            if any(a <= offset < b for a, b in spans):
                raise ValueError("chunk offset points inside a "
                                 "removed box; refusing")
            return offset - cut

        def rebuild(box_list, out):
            for typ, at, size, header, bad in box_list:
                if any(a == at and b == at + size for a, b in spans):
                    continue
                if typ in _CONTAINERS or typ == b"ilst":
                    kids, _e, _b = _boxes(f, at + header, at + size)
                    import io
                    buf = io.BytesIO()
                    rebuild(kids, buf)
                    body = buf.getvalue()
                    out.write(struct.pack(">I", 8 + len(body)) + typ
                              + body)
                elif typ in (b"stco", b"co64"):
                    body = bytearray(_read(f, at + header,
                                           size - header))
                    count = struct.unpack(">I", body[4:8])[0]
                    width = 4 if typ == b"stco" else 8
                    fmt = ">I" if width == 4 else ">Q"
                    for i in range(count):
                        pos = 8 + i * width
                        entry = struct.unpack(
                            fmt, body[pos:pos + width])[0]
                        struct.pack_into(fmt, body, pos,
                                         shifted(entry))
                    out.write(_read(f, at, header) + bytes(body))
                elif typ in _ZERO_TIMES:
                    body = bytearray(_read(f, at + header,
                                           size - header))
                    if body and body[0] == 1:
                        body[4:20] = b"\x00" * 16
                    elif len(body) >= 12:
                        body[4:12] = b"\x00" * 8
                    out.write(_read(f, at, header) + bytes(body))
                else:
                    done = 0
                    while done < size:
                        chunk = _read(f, at + done,
                                      min(1 << 20, size - done))
                        if not chunk:
                            break
                        out.write(chunk)
                        done += len(chunk)
                kept.append(typ.decode("latin1"))

        tmp = str(output_path) + ".tmp"
        try:
            with open(tmp, "wb") as out:
                rebuild(boxes, out)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
    os.replace(tmp, output_path)
    after = video_facts(output_path)
    with open(output_path, "rb") as f:
        out_boxes, _e, _b = _boxes(f, 0, after["size_bytes"])
        payload_after = _mdat_hash(f, out_boxes)
    warnings = []
    if "telemetry_gps_track" in after["metadata_leaks"] or \
            "timed_metadata_track" in after["metadata_leaks"]:
        warnings.append(
            "timed telemetry track RETAINED: box stripping does "
            "not remove a gpmd/djmd/camm GPS track (its samples "
            "live in mdat); re-mux keeping only video+audio "
            "before sharing, this output is not clean")
    if any(sc["rank"] >= 4 for sc in before.get("sidecars", [])):
        warnings.append(
            "GPS sidecar beside the ORIGINAL retained: stripping "
            "the video does not touch a same-stem .SRT/.GPX/.KML "
            "flight log; do not share the folder/zip, share the "
            "stripped file alone")
    if keep_provenance and after["metadata_census"].get(
            "c2pa_provenance"):
        warnings.append("C2PA provenance kept: binding not "
                         "verified, may need re-signing after strip")
    if not keep_provenance:
        warnings.append("provenance dropped: credential chain ended")
    return {
        "format": before["format"],
        "removed": [t.decode("latin1") for _a, _b, t in removed],
        "removed_bytes": sum(b - a for a, b in spans),
        "kept": kept, "warnings": warnings,
        "payload_sha256_before": payload_before,
        "payload_sha256_after": payload_after,
        "payload_identical": payload_before == payload_after,
        "share_gate_before": before["share_gate"],
        "share_gate_after": after["share_gate"],
        "leaks_after": after["metadata_leaks"],
        "verdict": "clean" if after["share_gate"].startswith("ok")
                   and payload_before == payload_after
                   else "inspect_output",
        "boundary": "mdat payload verbatim; frame/sample-hidden "
                    "data (LSB stego, watermark) and subtitle "
                    "text are NOT removed",
    }
