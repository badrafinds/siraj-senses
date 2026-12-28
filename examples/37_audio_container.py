"""Audio container ladder + strip: ears mirror of examples 35/36.

Players decode fmt/data or MPEG frames and skip the rest, so LIST
INFO tags, bext originator, unknown chunks and bytes appended after
the RIFF logical end travel invisibly; MP3 hides ID3v2 cover art /
GEOB embedded objects in front and ID3v1 behind. audio_facts now
censuses presence-only (values never echoed) with one share_gate,
and strip_audio_metadata removes it losslessly -- payload SHA-256
proven identical, C2PA provenance kept by default. Honest boundary:
sample-hidden data (LSB stego, watermark) is not removed.
Zero dependencies:  python3 examples/37_audio_container.py
"""
import pathlib, struct, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import audio_facts, strip_audio_metadata

def chunk(cid, data):
    return cid + struct.pack("<I", len(data)) + data \
        + (b"\x00" if len(data) & 1 else b"")

fmt = struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16)
info = chunk(b"LIST", b"INFO" + chunk(b"INAM", b"secret title\x00")
             + chunk(b"IART", b"secret name\x00"))
body = (b"WAVE" + chunk(b"fmt ", fmt) + info
        + chunk(b"c2pa", b"provenance-manifest")
        + chunk(b"data", b"\x00\x00" * 1600))
wav = b"RIFF" + struct.pack("<I", len(body)) + body \
    + b"PK\x03\x04" + b"x" * 60

with tempfile.TemporaryDirectory() as d:
    src, out = f"{d}/voice.wav", f"{d}/voice.clean.wav"
    pathlib.Path(src).write_bytes(wav)
    f = audio_facts(src)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']} "
          f"trailing={f['trailing_magic']}:{f['trailing_bytes']}")
    r = strip_audio_metadata(src, out)
    print(f"gate {r['share_gate_before']} -> {r['share_gate_after']}")
    print(f"removed={r['removed']} kept={r['kept']}")
    print(f"payload identical: {r['payload_identical']} "
          f"({r['payload_sha256_after'][:16]}...)")
    print(f"verdict={r['verdict']} boundary={r['boundary']}")
