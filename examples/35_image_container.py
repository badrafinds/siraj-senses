"""A picture is a container: trailing payloads + metadata leaks.

Decoders stop at the logical end (JPEG EOI, PNG IEND, GIF trailer,
declared BMP/WebP size) and ignore what follows -- so a ZIP or a
program appended there travels invisibly (EOF steganography /
polyglot). The header compartment leaks the other way: EXIF GPS,
device serials and PNG text keys ride along when an agent
re-shares a photo. image_facts now walks the structure to the
logical end, ranks trailing magic x size-share, and censuses
metadata PRESENCE ONLY (coordinates/values never echoed), ending
in one share_gate verdict.
Zero dependencies:  python3 examples/35_image_container.py
"""
import pathlib, struct, sys, tempfile, zlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import image_facts

def chunk(ctype, data):
    return (struct.pack(">I", len(data)) + ctype + data
            + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF))

ihdr = struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)
png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
       + chunk(b"IDAT", zlib.compress(b"\x00" * 52))
       + chunk(b"IEND", b""))
prompt_png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
              + chunk(b"tEXt", b"parameters\x00my private prompt")
              + chunk(b"IDAT", zlib.compress(b"\x00" * 52))
              + chunk(b"IEND", b""))

CASES = {
    "clean png": (png, ".png"),
    "png + zip polyglot": (png + b"PK\x03\x04" + b"x" * 100, ".png"),
    "png with prompt text chunk": (prompt_png, ".png"),
    "jpeg named .png": (b"\xff\xd8\xff\xc0" + struct.pack(
        ">HBHHB", 17, 8, 10, 10, 3) + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01"
        + b"\xff\xda" + struct.pack(">H", 12)
        + b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00\x00\xff\xd9", ".png"),
}
for name, (data, suffix) in CASES.items():
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(data); path = f.name
    facts = image_facts(path)
    print(f"{name}: gate={facts['share_gate']} "
          f"trailing={facts['trailing_bytes']}B/{facts['trailing_magic']} "
          f"leaks={facts['metadata_leaks']}"
          + (f" mismatch={facts['extension_mismatch']}"
             if "extension_mismatch" in facts else ""))
