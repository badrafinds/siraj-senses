"""Sidecar join: the flight log beside the video.

A stripped, clean MP4 shared as a folder/zip still leaks when a
same-stem sidecar rides beside it: DJI .SRT is a per-second GPS
flight log wearing a subtitle extension (first point ~home),
GPX/KML are tracks, .THM thumbnails carry their own EXIF, GoPro
.LRV / DJI .LRF are proxy clips, .M4A is separate audio.
video_facts censuses same-stem siblings by extension + presence-
only telemetry sniff (keywords, never coordinates); a telemetry
SRT ranks 4. strip_video_metadata warns the sidecar beside the
ORIGINAL is untouched -- share the stripped file alone.
Zero dependencies:  python3 examples/41_sidecar_join.py
"""
import pathlib, struct, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tests"))
from siraj_senses import strip_video_metadata, video_facts
from test_video_container import box

mvhd = box(b"mvhd", b"\x00" * 4 + struct.pack(">IIII", 0, 0, 1000, 5000)
           + b"\x00" * 80)
data = (box(b"ftyp", b"isom" + struct.pack(">I", 512) + b"isomiso2")
        + box(b"moov", mvhd) + box(b"mdat", b"P" * 200))

with tempfile.TemporaryDirectory() as d:
    src, out = f"{d}/DJI_0042.mp4", f"{d}/clean.mp4"
    pathlib.Path(src).write_bytes(data)
    pathlib.Path(f"{d}/DJI_0042.SRT").write_text(
        "1\n00:00:00,000 --> 00:00:01,000\n"
        "[latitude: 37.7749] [longitude: -122.4194] [rel_alt: 42.3]\n")
    pathlib.Path(f"{d}/DJI_0042.LRF").write_bytes(b"\x00" * 64)
    f = video_facts(src)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    print(f"sidecars={f['sidecars']}")
    r = strip_video_metadata(src, out)
    print(f"strip verdict={r['verdict']} "
          f"payload_identical={r['payload_identical']}")
    for w in r["warnings"]:
        print(f"warning: {w}")
    print(f"clean alone sidecars={video_facts(out)['sidecars']}")
