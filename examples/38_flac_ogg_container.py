"""FLAC/Ogg container mirror: blocks, pages, chains, strip proof.

FLAC readers skip APPLICATION/CUESHEET/PICTURE blocks and Vorbis
comments (LOCATION/CONTACT keys) ride along on re-share; PADDING
is specified zero, so nonzero padding is a hiding place. Ogg is
pages: a chained file carries a second logical stream, comment
packets carry the same keys, bytes after the last page are
trailing payload. audio_facts censuses presence-only (values
never echoed) with one share_gate; strip_audio_metadata keeps
FLAC STREAMINFO/SEEKTABLE + frames verbatim, empties Ogg comment
packets and re-pages (CRC recomputed, chain links kept --
deleting a link deletes audio). Payload SHA-256 proven.
Zero dependencies:  python3 examples/38_flac_ogg_container.py
"""
import pathlib, struct, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import audio_facts, strip_audio_metadata

def block(t, data, last=False):
    return bytes([(0x80 if last else 0) | t]) \
        + len(data).to_bytes(3, "big") + data

packed = (16000 << 44) | (15 << 36) | 16000
streaminfo = struct.pack(">HH", 4096, 4096) + b"\x00" * 6 \
    + packed.to_bytes(8, "big") + b"\x01" * 16
comment = struct.pack("<I", 7) + b"encoder" + struct.pack("<I", 2)
for pair in (b"TITLE=secret title", b"LOCATION=secret place"):
    comment += struct.pack("<I", len(pair)) + pair
flac = b"fLaC" + block(0, streaminfo) + block(4, comment) \
    + block(1, b"\x00" * 8 + b"hidden!!", last=True) \
    + b"\xff\xf8" + b"\x11" * 400

with tempfile.TemporaryDirectory() as d:
    src, out = f"{d}/voice.flac", f"{d}/voice.clean.flac"
    pathlib.Path(src).write_bytes(flac)
    f = audio_facts(src)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']} "
          f"keys={f['metadata_census']['comment_keys']}")
    r = strip_audio_metadata(src, out)
    print(f"gate {r['share_gate_before']} -> {r['share_gate_after']}")
    print(f"removed={r['removed']} kept={r['kept']}")
    print(f"payload identical: {r['payload_identical']} "
          f"({r['payload_sha256_after'][:16]}...)")
    print(f"verdict={r['verdict']} boundary={r['boundary']}")
