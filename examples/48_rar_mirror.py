"""RAR mirror: -p hides contents, not inventory.

A RAR header chain lists without the password: names, the
archive's original name + creation time, the comment, Unix owner
names, creation/access/nanosecond times, a BLAKE2sp content
hash, old-version markers, NTFS ACL/alternate-stream service
headers. Only header encryption (-hp) hides the inventory.
rar_facts censuses RAR5 + RAR4 presence-only;
strip_rar_metadata rebuilds the header chain dropping those
records and proves the file data areas identical.
Zero dependencies:  python3 examples/48_rar_mirror.py
"""
import pathlib, struct, sys, tempfile, zlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import rar_facts, strip_rar_metadata
from siraj_senses.rar import _vint_bytes as V


def header(htype, fields, extra=b"", data=b""):
    body = V(htype) + V((1 if extra else 0) | (2 if data else 0))
    if extra:
        body += V(len(extra))
    if data:
        body += V(len(data))
    body += fields + extra
    sized = V(len(body)) + body
    return struct.pack("<I", zlib.crc32(sized) & 0xFFFFFFFF) \
        + sized + data


def record(rtype, body):
    return V(len(V(rtype)) + len(body)) + V(rtype) + body


meta = record(2, V(0x03) + V(9) + b"secret42\x00"
              + struct.pack("<I", 1690000000))
main = header(1, V(0), meta)
owner = record(6, V(0x07) + V(6) + b"bachir" + V(5) + b"staff"
               + V(1000))
name = b".ssh/id_rsa"
data = b"KEYDATA"
fields = V(0x06) + V(len(data)) + V(0o100644)
fields += struct.pack("<I", 1700000000)
fields += struct.pack("<I", zlib.crc32(data) & 0xFFFFFFFF)
fields += V(0) + V(1) + V(len(name)) + name
archive = (b"Rar!\x1a\x07\x01\x00" + main
           + header(2, fields, owner, data) + header(5, V(0)))
with tempfile.TemporaryDirectory() as d:
    p = f"{d}/share.rar"
    pathlib.Path(p).write_bytes(archive)
    f = rar_facts(p)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    r = strip_rar_metadata(p, f"{d}/clean.rar")
    print(f"strip verdict={r['verdict']} "
          f"payload_identical={r['payload_identical']} "
          f"dropped={r['properties_dropped']}")
    print("sensitive name kept + warned:", r["warnings"][0])
