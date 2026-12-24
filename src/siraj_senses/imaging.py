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
