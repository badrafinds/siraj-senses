"""Video container mirror: MP4/MOV boxes + WebM/MKV EBML, strip proof.

Players decode the tracks moov/Segment describes and skip the
rest, so GPS atoms (©xyz, Apple location key), device/encoder
tags, unknown uuid boxes, nonzero free/Void padding, Matroska
embedded-file attachments and bytes appended after the last box
travel invisibly on re-share. video_facts censuses presence-only
(values never echoed) with one share_gate; strip_video_metadata
drops the leak boxes, zeroes structural times, rewrites stco/co64
chunk offsets for the removed bytes and proves the mdat payload
SHA-256 identical. EBML/fragmented strip is refused honestly.
Zero dependencies:  python3 examples/39_video_container.py
"""
import pathlib, struct, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tests"))
from siraj_senses import strip_video_metadata, video_facts
from test_video_container import make_mp4, make_webm

with tempfile.TemporaryDirectory() as d:
    src, out = f"{d}/clip.mp4", f"{d}/clip.clean.mp4"
    make_mp4(src)
    f = video_facts(src)
    print(f"mp4 gate={f['share_gate']} leaks={f['metadata_leaks']}")
    print(f"trailing={f['trailing_bytes']}B {f['trailing_kind']}")
    r = strip_video_metadata(src, out)
    print(f"gate {r['share_gate_before']} -> {r['share_gate_after']}")
    print(f"removed={r['removed']} ({r['removed_bytes']}B)")
    print(f"payload identical: {r['payload_identical']} "
          f"({r['payload_sha256_after'][:16]}...)")
    print(f"verdict={r['verdict']} boundary={r['boundary']}")
    webm = f"{d}/clip.webm"
    make_webm(webm)
    f = video_facts(webm)
    print(f"webm gate={f['share_gate']} leaks={f['metadata_leaks']}")
