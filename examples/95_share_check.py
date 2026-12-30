"""Share check: one gate for any file, magic over name.

Every container mirror answered "may I share this?" -- but each
had its own command, so you had to know the format before asking.
The files that bite are the ones whose name lies. share_check
sniffs the magic bytes, routes to the matching zero-model census
(image/audio/video/ZIP/TAR/SQLite/font/7z/RAR/ISO/ELF/PE/Mach-O/
Debian/document), and normalises every share_gate into one
verdict. A lying extension escalates; unknown is never clean;
text is share-with-note because content is not judged.

CLI form, exit code gates a batch (CI-friendly):
  siraj-senses share-check --brief dist/*

Zero deps:  python3 examples/95_share_check.py
"""
import pathlib, sys, tempfile, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import share_check

with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)
    (root / "notes.txt").write_text("hello\n")
    # an ELF binary wearing a .jpg name
    (root / "photo.jpg").write_bytes(
        b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\x00" * 56)
    with zipfile.ZipFile(root / "share.zip", "w") as z:
        z.writestr("a.txt", "hello")
        z.comment = b"made on my machine"
    (root / "mystery.png").write_bytes(bytes(range(256)) * 4)
    for name in ("notes.txt", "photo.jpg", "share.zip",
                 "mystery.png"):
        out = share_check(str(root / name))
        print(f"{out['verdict']:24} "
              f"{str(out['detected_format']):8} {name:12} "
              f"-> {out['routed_to']}")
        for reason in out["reasons"]:
            print(f"{'':24} {'':8}   {reason}")
