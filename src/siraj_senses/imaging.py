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
    return facts
