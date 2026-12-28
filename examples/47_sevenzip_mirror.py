"""7z mirror: the password hides contents, not inventory.

A .7z header (names, sizes, FILETIMEs, attributes, anti-item
deletion markers) sits at the end, usually compressed but not
encrypted -- anyone can list it without the password unless
header encryption (-mhe=on) was used. sevenzip_facts censuses
it presence-only (encoded headers decoded with stdlib LZMA);
strip_sevenzip_metadata drops times/attributes/dummy padding
and proves the packed payload identical.
Zero dependencies:  python3 examples/47_sevenzip_mirror.py
"""
import pathlib, struct, sys, tempfile, zlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import sevenzip_facts, strip_sevenzip_metadata
from siraj_senses.sevenzip import _varint_bytes as V


def prop(pid, body):
    return bytes([pid]) + V(len(body)) + body


payload = b"PAYLOAD" * 10
names = ["docs/report.txt", "deleted-draft.txt"]
files = b"\x05" + V(2)
files += prop(0x0E, b"\x40")          # 2nd entry: no stream
files += prop(0x10, b"\x80")          # ...because it is an anti-item
files += prop(0x11, b"\x00" + b"".join(
    n.encode("utf-16-le") + b"\x00\x00" for n in names))
for pid in (0x12, 0x13, 0x14):        # creation/access/modified
    files += prop(pid, b"\x01\x00"
                  + struct.pack("<Q", 133500000000000000) * 2)
files += prop(0x15, b"\x01\x00" + struct.pack("<I", 0x02) * 2)
files += b"\x00"
streams = (b"\x06" + V(0) + V(1) + b"\x09" + V(len(payload)) + b"\x00"
           + b"\x07\x0b" + V(1) + b"\x00" + V(1) + b"\x01\x00"
           + b"\x0c" + V(len(payload)) + b"\x00\x00")
header = b"\x01\x04" + streams + files + b"\x00"
start = struct.pack("<QQI", len(payload), len(header),
                    zlib.crc32(header) & 0xFFFFFFFF)
data = (b"7z\xbc\xaf'\x1c" + bytes([0, 4])
        + struct.pack("<I", zlib.crc32(start) & 0xFFFFFFFF)
        + start + payload + header)
with tempfile.TemporaryDirectory() as d:
    p = f"{d}/share.7z"
    pathlib.Path(p).write_bytes(data)
    f = sevenzip_facts(p)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    r = strip_sevenzip_metadata(p, f"{d}/clean.7z")
    print(f"strip verdict={r['verdict']} "
          f"payload_identical={r['payload_identical']} "
          f"dropped={r['properties_dropped']}")
    print("anti-item name kept + warned:", r["warnings"][0])
