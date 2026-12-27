"""Zero-model eyes: image facts + honest look() degradation.

Header facts need no model at all -- format, stored vs EXIF
display dimensions (phone photos are stored sideways; grounding
against the wrong axes mirrors every box), animation frames,
progressive JPEG, alpha. look() always returns those facts, runs
YOLO/PaddleOCR when installed, and names a pip hint for whichever
sense is missing instead of failing all-or-nothing or faking a
detection.
Zero dependencies:  python3 examples/26_image_facts.py
"""
import pathlib, struct, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import dispatch, image_facts

root = pathlib.Path(__file__).parents[1]
print("committed fixture:", image_facts(root / "tests/fixtures/photo.png"))

# a sideways phone photo: stored 4032x3024, EXIF orientation 6
entry = struct.pack("<HHI", 0x0112, 3, 1) + struct.pack("<H", 6) + b"\x00\x00"
tiff = b"II" + struct.pack("<HI", 42, 8) + struct.pack("<H", 1) \
    + entry + struct.pack("<I", 0)
app1 = b"Exif\x00\x00" + tiff
jpeg = (b"\xff\xd8"
        + b"\xff\xe1" + struct.pack(">H", len(app1) + 2) + app1
        + b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, 3024, 4032, 3)
        + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01" + b"\xff\xd9")
with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
    f.write(jpeg); phone = f.name
facts = image_facts(phone)
print("phone photo stored:", facts["width"], "x", facts["height"],
      "| display:", facts["display_width"], "x", facts["display_height"],
      "| portrait:", facts["portrait"], "|", facts["orientation"])

out = dispatch("senses_look", {"image_path": str(root / "tests/fixtures/photo.png")})
print("look senses_ran:", out["senses_ran"],
      "| missing:", [h["sense"] for h in out.get("missing_senses", [])])
