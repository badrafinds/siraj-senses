"""Selective lossless strip: the fix beside the share_gate.

image_facts (example 35) names GPS/serial/text leaks and trailing
payloads; this removes them at the container level -- pixel payload
copied byte-for-byte, never re-encoded -- while KEEPING what nuking
metadata destroys: EXIF orientation (portrait photos stay upright),
ICC colour, and C2PA provenance (privacy vs provenance conflict;
opt-outs are named in the receipt). The receipt proves the payload
SHA-256 identical and re-runs image_facts on the output. Honest
boundary: pixel-hidden data (LSB stego, invisible watermark) is
not removed, and the receipt says so.
Zero dependencies:  python3 examples/36_image_strip.py
"""
import pathlib, struct, sys, tempfile, zlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import strip_image_metadata

def chunk(ctype, data):
    return (struct.pack(">I", len(data)) + ctype + data
            + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF))

ihdr = struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)
png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
       + chunk(b"tEXt", b"parameters\x00my private prompt")
       + chunk(b"caBX", b"jumb-provenance-manifest")
       + chunk(b"IDAT", zlib.compress(b"\x00" * 52))
       + chunk(b"IEND", b"") + b"PK\x03\x04" + b"x" * 40)

with tempfile.TemporaryDirectory() as d:
    src, out = f"{d}/photo.png", f"{d}/photo.clean.png"
    pathlib.Path(src).write_bytes(png)
    r = strip_image_metadata(src, out)
    print(f"gate {r['share_gate_before']} -> {r['share_gate_after']}")
    print(f"removed={r['removed']} kept={r['kept']}")
    print(f"payload identical: {r['payload_identical']} "
          f"({r['payload_sha256_after'][:16]}...)")
    print(f"verdict={r['verdict']} warnings={r['warnings']}")
