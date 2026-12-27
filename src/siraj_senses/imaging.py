"""Image dimensions from file headers — pure stdlib, no Pillow needed.

Why: YOLO reports normalized boxes, PaddleOCR reports pixel boxes.
Grounding OCR text onto objects needs one coordinate system, so the
OCR adapter normalizes with the real image size read here.
"""
import struct

def image_size(path):
    """Return (width, height) for PNG/JPEG/GIF/BMP/WebP, else None."""
    with open(path, "rb") as f:
        head = f.read(64 * 1024)
    if len(head) < 24:
        return None
    if head[:8] == b"\x89PNG\r\n\x1a\n":                       # PNG IHDR
        return struct.unpack(">II", head[16:24])
    if head[:6] in (b"GIF87a", b"GIF89a"):                    # GIF
        return struct.unpack("<HH", head[6:10])
    if head[:2] == b"BM":                                     # BMP
        w, h = struct.unpack("<ii", head[18:26])
        return (w, abs(h))
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":         # WebP
        if head[12:16] == b"VP8X":
            w = 1 + int.from_bytes(head[24:27], "little")
            h = 1 + int.from_bytes(head[27:30], "little")
            return (w, h)
        if head[12:16] == b"VP8L":
            b = int.from_bytes(head[21:25], "little")
            return ((b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1)
        return None
    if head[:2] == b"\xff\xd8":                               # JPEG SOF scan
        i = 2
        while i + 9 < len(head):
            if head[i] != 0xFF:
                i += 1; continue
            marker = head[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):                  # SOF0/1/2
                h, w = struct.unpack(">HH", head[i + 5:i + 9])
                return (w, h)
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2; continue
            i += 2 + struct.unpack(">H", head[i + 2:i + 4])[0]
    return None

def normalize_bbox(box, size):
    """Pixel (x1,y1,x2,y2) + (w,h) -> normalized 0..1, clamped."""
    w, h = size
    if not w or not h:
        raise ValueError("image size must be non-zero")
    clamp = lambda v: min(1.0, max(0.0, v))
    return (clamp(box[0] / w), clamp(box[1] / h),
            clamp(box[2] / w), clamp(box[3] / h))

_PNG_COLOR = {0: "grayscale", 2: "rgb", 3: "palette",
              4: "grayscale+alpha", 6: "rgba"}
_EXIF_ORIENTATION = {1: "normal", 2: "flip-horizontal", 3: "rotate-180",
                     4: "flip-vertical", 5: "transpose",
                     6: "rotate-90-cw", 7: "transverse",
                     8: "rotate-90-ccw"}

def _jpeg_exif_orientation(head):
    """EXIF orientation (1-8) from a JPEG APP1 segment, else None.

    Phone photos are usually stored sideways with orientation 6/8:
    width/height from the SOF are the STORED size, not what a viewer
    shows. Grounding boxes against the wrong axes mirrors every
    detection, so the facts report both.
    """
    i = 2
    while i + 4 <= len(head):
        if head[i] != 0xFF:
            return None
        marker = head[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2; continue
        if marker == 0xDA:                      # start of scan: done
            return None
        seg_len = struct.unpack(">H", head[i + 2:i + 4])[0]
        seg = head[i + 4:i + 2 + seg_len]
        if marker == 0xE1 and seg[:6] == b"Exif\x00\x00":
            tiff = seg[6:]
            if len(tiff) < 8:
                return None
            endian = "<" if tiff[:2] == b"II" else ">" if tiff[:2] == b"MM" else None
            if endian is None:
                return None
            ifd = struct.unpack(endian + "I", tiff[4:8])[0]
            if ifd + 2 > len(tiff):
                return None
            count = struct.unpack(endian + "H", tiff[ifd:ifd + 2])[0]
            for n in range(count):
                e = tiff[ifd + 2 + 12 * n:ifd + 14 + 12 * n]
                if len(e) < 12:
                    return None
                tag, typ = struct.unpack(endian + "HH", e[:4])
                if tag == 0x0112 and typ == 3:  # Orientation, SHORT
                    val = struct.unpack(endian + "H", e[8:10])[0]
                    return val if 1 <= val <= 8 else None
            return None
        i += 2 + seg_len
    return None

# --- Trailing-payload + metadata-leak ladder (run #34) -------------
# A picture is a container too. Decoders stop at the logical end
# (JPEG EOI, PNG IEND, GIF trailer, BMP/WebP declared size) and
# ignore whatever follows, so an appended archive/program travels
# invisibly (EOF steganography / polyglot; MITRE T1027.003) -- and
# the header compartment (EXIF GPS, device serials, PNG text keys,
# XMP/C2PA) leaks where/when/who when an agent re-shares the file.
# Verdict = trailing magic x size-share, beside a metadata census
# that reports PRESENCE ONLY: coordinates, serials, comment and
# text-chunk values are never echoed. Structural walk only --
# entropy data is scanned for markers, never decoded, and a naive
# byte search is never used (EXIF thumbnails carry their own EOI,
# IDAT bytes can spell IEND).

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
    (b"\xff\xd8", "nested_jpeg", 3),
    (b"\x89PNG", "nested_png", 3),
]
_EXIF_LEAK_TAGS = {0x8825: "gps", 0x010F: "device_make",
                   0x0110: "device_model", 0x0132: "datetime",
                   0x013B: "artist", 0x02BC: "xmp_packet"}
_EXT_FORMAT = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png",
               ".gif": "gif", ".bmp": "bmp", ".webp": "webp"}


def _exif_leak_tags(seg):
    """Presence-only leak census from an EXIF APP1 segment body."""
    found = []
    tiff = seg[6:]
    if len(tiff) < 8:
        return found
    endian = "<" if tiff[:2] == b"II" else ">" if tiff[:2] == b"MM" else None
    if endian is None:
        return found
    def walk(ifd, depth=0):
        if depth > 3 or ifd + 2 > len(tiff):
            return
        count = struct.unpack(endian + "H", tiff[ifd:ifd + 2])[0]
        for n in range(min(count, 256)):
            e = tiff[ifd + 2 + 12 * n:ifd + 14 + 12 * n]
            if len(e) < 12:
                return
            tag = struct.unpack(endian + "H", e[:2])[0]
            if tag in _EXIF_LEAK_TAGS:
                found.append(_EXIF_LEAK_TAGS[tag])
            if tag == 0x8769:            # Exif sub-IFD: serials live here
                sub = struct.unpack(endian + "I", e[8:12])[0]
                if sub + 2 <= len(tiff):
                    c2 = struct.unpack(endian + "H", tiff[sub:sub + 2])[0]
                    for m in range(min(c2, 256)):
                        e2 = tiff[sub + 2 + 12 * m:sub + 14 + 12 * m]
                        if len(e2) < 12:
                            break
                        t2 = struct.unpack(endian + "H", e2[:2])[0]
                        if t2 in (0xA431, 0xA435):
                            found.append("device_serial")
                        if t2 == 0x9003:
                            found.append("datetime_original")
    walk(struct.unpack(endian + "I", tiff[4:8])[0])
    return found


def _container_walk(path, fmt, size_bytes):
    """(logical_end|None, metadata_leaks, census) by structural walk."""
    leaks, census = [], {}
    with open(path, "rb") as f:
        if fmt == "png":
            f.seek(8)
            while True:
                hdr = f.read(8)
                if len(hdr) < 8:
                    return None, leaks, census
                length = struct.unpack(">I", hdr[:4])[0]
                ctype = hdr[4:8].decode("latin1")
                census[ctype] = census.get(ctype, 0) + 1
                if ctype in ("tEXt", "zTXt", "iTXt"):
                    key = f.read(min(length, 80)).split(b"\x00")[0]
                    leaks.append("png_text:" + key.decode("latin1", "replace")[:40])
                    f.seek(length - min(length, 80) + 4, 1)
                elif ctype == "eXIf":
                    leaks.append("exif")
                    f.seek(length + 4, 1)
                elif ctype == "caBX":
                    leaks.append("c2pa_provenance")
                    f.seek(length + 4, 1)
                else:
                    f.seek(length + 4, 1)
                if ctype == "IEND":
                    return f.tell(), leaks, census
                if f.tell() > size_bytes:
                    return None, leaks, census
        if fmt == "bmp":
            f.seek(2)
            declared = struct.unpack("<I", f.read(4))[0]
            return (declared if 54 <= declared <= size_bytes else None), leaks, census
        if fmt == "webp":
            f.seek(4)
            declared = struct.unpack("<I", f.read(4))[0] + 8
            f.seek(12)
            while f.tell() + 8 <= min(declared, size_bytes):
                hdr = f.read(8)
                ctype = hdr[:4].decode("latin1")
                length = struct.unpack("<I", hdr[4:8])[0]
                census[ctype] = census.get(ctype, 0) + 1
                if ctype == "EXIF":
                    leaks.append("exif")
                if ctype == "XMP ":
                    leaks.append("xmp_packet")
                f.seek(length + (length & 1), 1)
            return (declared if declared <= size_bytes else None), leaks, census
        if fmt == "gif":
            head = f.read(13)
            i = 13
            if len(head) == 13 and head[10] & 0x80:
                i += 3 * (2 ** ((head[10] & 7) + 1))
            f.seek(i)
            def skip_sub():
                while True:
                    n = f.read(1)
                    if not n or n == b"\x00":
                        return bool(n)
                    f.seek(n[0], 1)
            while True:
                b = f.read(1)
                if not b:
                    return None, leaks, census
                if b == b"\x3b":
                    return f.tell(), leaks, census
                if b == b"\x21":
                    label = f.read(1)
                    if label == b"\xfe":
                        leaks.append("gif_comment")
                    if not skip_sub():
                        return None, leaks, census
                elif b == b"\x2c":
                    packed = f.read(9)
                    if len(packed) < 9:
                        return None, leaks, census
                    if packed[8] & 0x80:
                        f.seek(3 * (2 ** ((packed[8] & 7) + 1)), 1)
                    f.read(1)                     # LZW minimum code size
                    if not skip_sub():
                        return None, leaks, census
                else:
                    return None, leaks, census
        if fmt == "jpeg":
            f.seek(2)
            while True:
                pos = f.tell()
                two = f.read(2)
                if len(two) < 2 or two[0] != 0xFF:
                    return None, leaks, census
                marker = two[1]
                if marker == 0xD9:
                    return f.tell(), leaks, census
                if marker == 0x01 or 0xD0 <= marker <= 0xD8:
                    continue
                raw = f.read(2)
                if len(raw) < 2:
                    return None, leaks, census
                seg_len = struct.unpack(">H", raw)[0]
                if seg_len < 2:
                    return None, leaks, census
                if marker == 0xDA:                # SOS: entropy scan
                    f.seek(seg_len - 2, 1)
                    carry = b""
                    while True:
                        chunk = f.read(65536)
                        if not chunk:
                            return None, leaks, census
                        buf = carry + chunk
                        base = f.tell() - len(buf)
                        j = 0
                        while True:
                            k = buf.find(b"\xff", j)
                            if k < 0 or k + 1 >= len(buf):
                                carry = buf[k:] if k >= 0 else b""
                                break
                            nxt = buf[k + 1]
                            if nxt == 0x00 or 0xD0 <= nxt <= 0xD7:
                                j = k + 2; continue
                            if nxt == 0xFF:
                                j = k + 1; continue
                            if nxt == 0xD9:
                                return base + k + 2, leaks, census
                            # another marker (multi-scan): resume walk
                            f.seek(base + k)
                            break
                        else:
                            continue
                        if carry == b"" and j == 0:
                            break
                        if f.tell() != base + len(buf):
                            break
                    continue
                seg = f.read(seg_len - 2)
                name = f"APP{marker - 0xE0}" if 0xE0 <= marker <= 0xEF else hex(marker)
                census[name] = census.get(name, 0) + 1
                if marker == 0xE1 and seg[:6] == b"Exif\x00\x00":
                    leaks.extend(_exif_leak_tags(seg) or ["exif"])
                elif marker == 0xE1 and b"xmp" in seg[:40].lower():
                    leaks.append("xmp_packet")
                elif marker == 0xEB or b"jumb" in seg[:16].lower():
                    leaks.append("c2pa_provenance")
                elif marker == 0xED:
                    leaks.append("iptc")
                elif marker == 0xFE:
                    leaks.append("jpeg_comment")
    return None, leaks, census


def _trailing_and_leaks(path, facts):
    fmt, size_bytes = facts["format"], facts["bytes"]
    import os
    ext = os.path.splitext(str(path))[1].lower()
    if ext in _EXT_FORMAT and _EXT_FORMAT[ext] != fmt:
        facts["extension_mismatch"] = f"{ext} file is really {fmt}"
    try:
        end, leaks, census = _container_walk(path, fmt, size_bytes)
    except (OSError, struct.error):
        end, leaks, census = None, [], {}
    leaks = sorted(set(leaks))
    facts["metadata_leaks"] = leaks
    facts["metadata_census"] = census
    if any(x == "gps" for x in leaks):
        leak_rank, leak_risk = 4, "gps_location_present_strip_before_sharing"
    elif "device_serial" in leaks:
        leak_rank, leak_risk = 3, "device_serial_present_strip_before_sharing"
    elif leaks:
        leak_rank, leak_risk = 2, "metadata_present_strip_before_sharing"
    else:
        leak_rank, leak_risk = 0, None
    facts["metadata_leak_rank"] = leak_rank
    facts["metadata_leak_risk"] = leak_risk
    if end is None:
        facts.update(logical_end=None, trailing_bytes=None,
                     trailing_risk="logical_end_not_found_uninspected",
                     trailing_rank=2)
    else:
        trailing = size_bytes - end
        facts["logical_end"] = end
        facts["trailing_bytes"] = trailing
        facts["trailing_share"] = round(trailing / size_bytes, 4) if size_bytes else 0
        if trailing == 0:
            facts.update(trailing_magic=None, trailing_risk=None, trailing_rank=0)
        else:
            with open(path, "rb") as f:
                f.seek(end)
                magic_head = f.read(512)
            kind, rank = "unknown_bytes", 2
            for prefix, k, r in _TRAILING_MAGIC:
                if magic_head.startswith(prefix):
                    kind, rank = k, r
                    break
            else:
                if magic_head.strip() and all(9 <= c < 127 or c in (10, 13)
                                              for c in magic_head.strip()):
                    kind = "text"
            if rank == 2 and facts["trailing_share"] >= 0.5 and trailing >= 1024:
                rank, kind = 3, kind + "_majority_of_file"
            facts.update(trailing_magic=kind, trailing_rank=rank,
                         trailing_risk="bytes_after_logical_end_" + kind)
    facts["share_gate"] = (
        "do_not_share_trailing_payload" if facts["trailing_rank"] >= 3 else
        "strip_metadata_first" if leak_rank >= 2 else
        "inspect_trailing_bytes_first" if facts["trailing_rank"] == 2 else
        "ok_no_trailing_or_leak_found")
    facts["container_basis"] = "structural walk to logical end; presence-only metadata census, values never echoed"


def image_facts(path):
    """Everything the file header honestly proves, pure stdlib.

    Eyes with zero models: format, stored + display dimensions (EXIF
    orientation applied), aspect, megapixels, bit depth / color type,
    animation frames, progressive JPEG, alpha. What it never does:
    guess content. Unknown or truncated files say so in the dict
    instead of raising or inventing numbers.
    """
    import os
    size_bytes = os.path.getsize(path)          # missing file raises
    with open(path, "rb") as f:
        head = f.read(256 * 1024)
    facts = {"path": str(path), "bytes": size_bytes, "format": None,
             "width": None, "height": None, "truncated": False}
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        facts["format"] = "png"
        if len(head) < 33 or head[12:16] != b"IHDR":
            facts["truncated"] = True; return facts
        w, h = struct.unpack(">II", head[16:24])
        facts.update(width=w, height=h, bit_depth=head[24],
                     color_type=_PNG_COLOR.get(head[25], f"unknown({head[25]})"),
                     interlaced=bool(head[28]))
        # walk chunks for APNG frame count (acTL) within what we read
        i = 8
        while i + 8 <= len(head):
            length = struct.unpack(">I", head[i:i + 4])[0]
            ctype = head[i + 4:i + 8]
            if ctype == b"acTL" and i + 12 <= len(head):
                facts["animated"] = True
                facts["frames"] = struct.unpack(">I", head[i + 8:i + 12])[0]
            if ctype in (b"IDAT", b"IEND"):
                break
            i += 12 + length
    elif head[:6] in (b"GIF87a", b"GIF89a"):
        facts["format"] = "gif"
        if len(head) < 13:
            facts["truncated"] = True; return facts
        w, h = struct.unpack("<HH", head[6:10])
        facts.update(width=w, height=h,
                     color_depth_bits=((head[10] >> 4) & 7) + 1)
        # image descriptors 0x2C at block starts are not safely
        # countable by byte scan (compressed data contains 0x2C);
        # walk sub-blocks properly instead.
        frames, i = 0, 13
        if head[10] & 0x80:
            i += 3 * (2 ** ((head[10] & 7) + 1))
        def skip_sub_blocks(j):
            while j < len(head) and head[j]:
                j += 1 + head[j]
            return j + 1
        while i < len(head):
            b = head[i]
            if b == 0x3B:
                break
            if b == 0x21:                       # extension
                i = skip_sub_blocks(i + 2)
            elif b == 0x2C:                     # image descriptor
                frames += 1
                if i + 10 > len(head):
                    facts["truncated"] = True; break
                packed = head[i + 9]
                i += 10
                if packed & 0x80:
                    i += 3 * (2 ** ((packed & 7) + 1))
                i = skip_sub_blocks(i + 1)      # + LZW min code size
            else:
                facts["truncated"] = True; break
        else:
            facts["truncated"] = size_bytes > len(head)
        facts["frames"] = frames
        facts["animated"] = frames > 1
    elif head[:2] == b"BM":
        facts["format"] = "bmp"
        if len(head) < 30:
            facts["truncated"] = True; return facts
        w, h = struct.unpack("<ii", head[18:26])
        facts.update(width=w, height=abs(h), top_down=h < 0,
                     bit_depth=struct.unpack("<H", head[28:30])[0])
    elif head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        facts["format"] = "webp"
        kind = head[12:16]
        facts["variant"] = {b"VP8X": "extended", b"VP8L": "lossless",
                            b"VP8 ": "lossy"}.get(kind, "unknown")
        if kind == b"VP8X" and len(head) >= 30:
            flags = head[20]
            facts.update(animated=bool(flags & 0x02),
                         has_alpha=bool(flags & 0x10),
                         width=1 + int.from_bytes(head[24:27], "little"),
                         height=1 + int.from_bytes(head[27:30], "little"))
        elif kind == b"VP8L" and len(head) >= 25:
            bits = int.from_bytes(head[21:25], "little")
            facts.update(has_alpha=bool((bits >> 28) & 1),
                         width=(bits & 0x3FFF) + 1,
                         height=((bits >> 14) & 0x3FFF) + 1)
        elif kind == b"VP8 " and len(head) >= 30:
            facts.update(width=struct.unpack("<H", head[26:28])[0] & 0x3FFF,
                         height=struct.unpack("<H", head[28:30])[0] & 0x3FFF)
        else:
            facts["truncated"] = True
    elif head[:2] == b"\xff\xd8":
        facts["format"] = "jpeg"
        orient = _jpeg_exif_orientation(head)
        if orient:
            facts["exif_orientation"] = orient
            facts["orientation"] = _EXIF_ORIENTATION[orient]
        i = 2
        while i + 9 < len(head):
            if head[i] != 0xFF:
                i += 1; continue
            marker = head[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", head[i + 5:i + 9])
                facts.update(width=w, height=h, bit_depth=head[i + 4],
                             components=head[i + 9],
                             progressive=marker == 0xC2)
                break
            if marker == 0xDA:
                break
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2; continue
            i += 2 + struct.unpack(">H", head[i + 2:i + 4])[0]
        else:
            facts["truncated"] = True
        if facts["width"] is None:
            facts["truncated"] = True
    else:
        return facts                            # unknown: say so
    w, h = facts["width"], facts["height"]
    if w and h:
        facts["aspect_ratio"] = round(w / h, 4)
        facts["megapixels"] = round(w * h / 1_000_000, 3)
        swap = facts.get("exif_orientation", 1) >= 5
        facts["display_width"], facts["display_height"] = (h, w) if swap else (w, h)
        facts["portrait"] = facts["display_height"] > facts["display_width"]
    _trailing_and_leaks(path, facts)
    return facts
