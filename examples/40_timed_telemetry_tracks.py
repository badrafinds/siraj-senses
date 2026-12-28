"""Timed telemetry tracks: the GPS that is a track, not a tag.

GoPro (gpmd/GPMF), DJI (djmd/dbgi) and Google CAMM (camm) write
per-second GPS as a timed track beside video+audio. Clearing tags
or stripping metadata boxes leaves that track in place, so
video_facts censuses handler+codec per track (rank 4) and
strip_video_metadata warns RETAINED instead of calling the output
clean. Matroska subtitle tracks (S_* / type 17, where DJI-style
GPS captions ride) are named too. Handler names are classified,
never echoed.
Zero dependencies:  python3 examples/40_timed_telemetry_tracks.py
"""
import pathlib, struct, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tests"))
from siraj_senses import strip_video_metadata, video_facts
from test_video_container import box


def trak(handler, codec, name=b""):
    hdlr = box(b"hdlr", b"\x00" * 8 + handler + b"\x00" * 12 + name)
    stsd = box(b"stsd", b"\x00" * 4 + struct.pack(">I", 1)
               + box(codec, b"\x00" * 16))
    return box(b"trak", box(b"mdia", hdlr + box(
        b"minf", box(b"stbl", stsd))))


mvhd = box(b"mvhd", b"\x00" * 4 + struct.pack(">IIII", 0, 0, 1000, 5000)
           + b"\x00" * 80)
moov = box(b"moov", mvhd + trak(b"vide", b"avc1")
           + trak(b"meta", b"gpmd", b"\tGoPro MET\x00")
           + trak(b"meta", b"djmd"))
data = (box(b"ftyp", b"isom" + struct.pack(">I", 512) + b"isomiso2")
        + moov + box(b"mdat", b"P" * 200))

with tempfile.TemporaryDirectory() as d:
    src, out = f"{d}/drone.mp4", f"{d}/drone.clean.mp4"
    pathlib.Path(src).write_bytes(data)
    f = video_facts(src)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    print(f"timed_tracks={f['metadata_census']['timed_tracks']}")
    r = strip_video_metadata(src, out)
    print(f"strip verdict={r['verdict']} "
          f"payload_identical={r['payload_identical']}")
    for w in r["warnings"]:
        print(f"warning: {w}")
