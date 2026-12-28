import os, pathlib, struct, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import strip_video_metadata, video_facts
from siraj_senses.tools import dispatch, tool_schemas


def box(typ, body):
    return struct.pack(">I", 8 + len(body)) + typ + body


def make_mp4(path, trailing=b"PK\x03\x04" + b"Z" * 200):
    ftyp = box(b"ftyp", b"isom" + struct.pack(">I", 512) + b"isomiso2")
    free = box(b"free", b"\x00" * 4 + b"hidn!!xx")
    mvhd = box(b"mvhd", b"\x00\x00\x00\x00"
               + struct.pack(">IIII", 3900000000, 3900000000, 1000, 5000)
               + b"\x00" * 80)
    tkhd = box(b"tkhd", b"\x00\x00\x00\x07"
               + struct.pack(">II", 3900000000, 3900000000)
               + b"\x00" * 72 + struct.pack(">II", 1920 << 16, 1080 << 16))
    hdlr = box(b"hdlr", b"\x00" * 8 + b"vide" + b"\x00" * 12)
    stsd = box(b"stsd", b"\x00" * 4 + struct.pack(">I", 1)
               + box(b"avc1", b"\x00" * 70))
    payload = b"\x00\x00\x00\x05\x65" + b"P" * 500

    def moov(chunk_offset):
        stco = box(b"stco", b"\x00" * 4 + struct.pack(">II", 1,
                                                      chunk_offset))
        trak = box(b"trak", tkhd + box(b"mdia", hdlr + box(
            b"minf", box(b"stbl", stsd + stco))))
        udta = box(b"udta", box(b"\xa9xyz", b"+37.7749-122.4194/")
                   + box(b"\xa9too", b"Lavf-secret"))
        key = b"com.apple.quicktime.location.ISO6709"
        keys = box(b"keys", b"\x00" * 4 + struct.pack(">I", 1)
                   + struct.pack(">I", 8 + len(key)) + b"mdta" + key)
        meta = box(b"meta", b"\x00" * 4 + keys
                   + box(b"ilst", box(b"\x00\x00\x00\x01",
                                       box(b"data", b"secret-coords"))))
        return box(b"moov", mvhd + trak + udta + meta)

    uuid = box(b"uuid", b"\x11" * 16 + b"vendor-secret")
    prefix_len = len(ftyp) + len(free) + len(moov(0)) + len(uuid)
    data = (ftyp + free + moov(prefix_len + 8) + uuid
            + box(b"mdat", payload) + trailing)
    pathlib.Path(path).write_bytes(data)
    return payload


def ebml(eid, body):
    # size vint: smallest width that fits, marker bit set
    for width in (1, 2, 4, 8):
        if len(body) < (1 << (7 * width)) - 1:
            size = ((1 << (7 * width)) | len(body)).to_bytes(width, "big")
            return eid + size + body
    raise ValueError


def make_webm(path):
    info = ebml(b"\x15\x49\xa9\x66",
                ebml(b"\x4d\x80", b"secret-muxer")
                + ebml(b"\x57\x41", b"secret-writer")
                + ebml(b"\x44\x61", b"\x00" * 8))
    track = ebml(b"\xae", ebml(b"\x83", b"\x01")
                 + ebml(b"\x86", b"V_VP9")
                 + ebml(b"\x53\x6e", b"secret track name")
                 + ebml(b"\xe0", ebml(b"\xb0", (1280).to_bytes(2, "big"))
                        + ebml(b"\xba", (720).to_bytes(2, "big"))))
    attach = ebml(b"\x19\x41\xa4\x69", ebml(b"\x61\xa7",
                  ebml(b"\x46\x6e", b"secret-name.pdf")
                  + ebml(b"\x46\x60", b"application/pdf")
                  + ebml(b"\x46\x5c", b"%PDF-secret")))
    tags = ebml(b"\x12\x54\xc3\x67", ebml(b"\x73\x73", ebml(
        b"\x67\xc8", ebml(b"\x45\xa3", b"LOCATION")
        + ebml(b"\x44\x87", b"secret-coords"))))
    void = ebml(b"\xec", b"\x00\x00hidnxx")
    segment = ebml(b"\x18\x53\x80\x67", info
                   + ebml(b"\x16\x54\xae\x6b", track)
                   + attach + tags + void
                   + ebml(b"\x1f\x43\xb6\x75", b"\x00" * 100))
    header = ebml(b"\x1a\x45\xdf\xa3", ebml(b"\x42\x82", b"webm"))
    pathlib.Path(path).write_bytes(header + segment)


class VideoContainer(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)

    def test_mp4_census_presence_only(self):
        p = f"{self.d.name}/clip.mp4"
        make_mp4(p)
        f = video_facts(p)
        self.assertEqual(f["format"], "mp4")
        self.assertTrue(f["metadata_census"]["faststart"])
        self.assertEqual(f["metadata_census"]["duration_seconds"], 5.0)
        self.assertEqual(f["metadata_census"]["codecs"], ["avc1"])
        self.assertEqual(f["metadata_census"]["track_dimensions"],
                         [[1920, 1080]])
        for leak in ("gps_location_atom", "gps_location_key",
                     "encoder_string", "unknown_uuid_box",
                     "nonzero_padding_box", "structural_creation_time"):
            self.assertIn(leak, f["metadata_leaks"])
        self.assertEqual(f["trailing_kind"], "archive_zip_polyglot")
        self.assertEqual(f["share_gate"],
                         "do_not_share_trailing_payload")
        blob = str(f)
        for secret in ("37.7749", "Lavf-secret", "secret-coords",
                       "vendor-secret", "hidn!!"):
            self.assertNotIn(secret, blob)

    def test_mp4_strip_proves_payload_and_fixes_offsets(self):
        p, out = f"{self.d.name}/clip.mp4", f"{self.d.name}/clean.mp4"
        payload = make_mp4(p)
        r = strip_video_metadata(p, out)
        self.assertTrue(r["payload_identical"])
        self.assertEqual(r["verdict"], "clean")
        self.assertEqual(r["leaks_after"], [])
        self.assertIn("udta", r["removed"])
        self.assertIn("trailing", r["removed"])
        data = pathlib.Path(out).read_bytes()
        self.assertIn(payload, data)
        # stco now points exactly at the payload
        at = data.index(b"stco")
        entry = struct.unpack(">I", data[at + 12:at + 16])[0]
        self.assertEqual(data[entry:entry + len(payload)], payload)
        for secret in (b"37.7749", b"Lavf-secret", b"vendor-secret",
                       b"hidn!!", b"PK\x03\x04"):
            self.assertNotIn(secret, data)

    def test_webm_census_presence_only(self):
        p = f"{self.d.name}/clip.webm"
        make_webm(p)
        f = video_facts(p)
        self.assertEqual(f["format"], "webm")
        self.assertEqual(f["metadata_census"]["codecs"], ["V_VP9"])
        self.assertEqual(f["metadata_census"]["pixel_width"], 1280)
        for leak in ("gps_location_tag", "embedded_file_attachment",
                     "nonzero_void_element", "muxing_app_fingerprint",
                     "track_name"):
            self.assertIn(leak, f["metadata_leaks"])
        self.assertEqual(f["share_gate"], "strip_metadata_first")
        blob = str(f)
        for secret in ("secret-coords", "secret-name", "secret-muxer",
                       "secret track", "hidn!!"):
            self.assertNotIn(secret, blob)

    def test_strip_refuses_ebml_fragmented_and_in_place(self):
        p = f"{self.d.name}/clip.webm"
        make_webm(p)
        with self.assertRaises(ValueError):
            strip_video_metadata(p, f"{self.d.name}/out.webm")
        self.assertFalse(os.path.exists(f"{self.d.name}/out.webm"))
        m = f"{self.d.name}/clip.mp4"
        make_mp4(m, trailing=b"")
        with self.assertRaises(ValueError):
            strip_video_metadata(m, m)
        data = pathlib.Path(m).read_bytes() + box(b"moof", b"\x00" * 8)
        pathlib.Path(m).write_bytes(data)
        with self.assertRaises(ValueError):
            strip_video_metadata(m, f"{self.d.name}/out.mp4")

    def test_unknown_and_extension_mismatch(self):
        p = f"{self.d.name}/clip.mp4"
        pathlib.Path(p).write_bytes(b"not a video at all........")
        f = video_facts(p)
        self.assertEqual(f["format"], "unknown")
        make_mp4(p)
        os.rename(p, f"{self.d.name}/clip.mov")
        f = video_facts(f"{self.d.name}/clip.mov")
        self.assertTrue(f["extension_mismatch"])

    def test_timed_telemetry_tracks_rank_and_survive_strip(self):
        def trak(handler, codec, name=b""):
            hdlr = box(b"hdlr", b"\x00" * 8 + handler + b"\x00" * 12
                       + name)
            stsd = box(b"stsd", b"\x00" * 4 + struct.pack(">I", 1)
                       + box(codec, b"\x00" * 16))
            return box(b"trak", box(b"mdia", hdlr + box(
                b"minf", box(b"stbl", stsd))))
        mvhd = box(b"mvhd", b"\x00" * 4
                   + struct.pack(">IIII", 0, 0, 1000, 5000)
                   + b"\x00" * 80)
        moov = box(b"moov", mvhd + trak(b"vide", b"avc1")
                   + trak(b"meta", b"gpmd", b"\tGoPro MET\x00")
                   + trak(b"meta", b"djmd")
                   + trak(b"meta", b"camm")
                   + trak(b"tmcd", b"tmcd"))
        data = (box(b"ftyp", b"isom" + struct.pack(">I", 512)
                    + b"isomiso2")
                + moov + box(b"mdat", b"P" * 200))
        p, out = f"{self.d.name}/drone.mp4", f"{self.d.name}/o.mp4"
        pathlib.Path(p).write_bytes(data)
        f = video_facts(p)
        self.assertIn("telemetry_gps_track", f["metadata_leaks"])
        self.assertIn("timed_metadata_track", f["metadata_leaks"])
        self.assertIn("timecode_track", f["metadata_leaks"])
        self.assertEqual(f["leak_rank"], 4)
        self.assertEqual(f["share_gate"], "strip_metadata_first")
        families = {t["family"] for t in
                    f["metadata_census"]["timed_tracks"]}
        self.assertTrue({"gopro_gpmf", "dji_timed_metadata",
                         "google_camm", "timecode"} <= families)
        self.assertNotIn("GoPro MET", str(f))  # name classified only
        r = strip_video_metadata(p, out)
        self.assertTrue(r["payload_identical"])
        self.assertEqual(r["verdict"], "inspect_output")
        self.assertIn("telemetry_gps_track", r["leaks_after"])
        self.assertTrue(any("RETAINED" in w for w in r["warnings"]))

    def test_matroska_subtitle_track_named(self):
        track = ebml(b"\xae", ebml(b"\x83", b"\x11")
                     + ebml(b"\x86", b"S_TEXT/UTF8"))
        segment = ebml(b"\x18\x53\x80\x67",
                       ebml(b"\x16\x54\xae\x6b", track)
                       + ebml(b"\x1f\x43\xb6\x75", b"\x00" * 50))
        header = ebml(b"\x1a\x45\xdf\xa3", ebml(b"\x42\x82", b"matroska"))
        p = f"{self.d.name}/clip.mkv"
        pathlib.Path(p).write_bytes(header + segment)
        f = video_facts(p)
        self.assertIn("subtitle_text_track", f["metadata_leaks"])
        self.assertEqual(f["metadata_census"]["timed_tracks"][0]
                         ["family"], "subtitle")

    def test_telemetry_srt_sidecar_rank4_no_values_echoed(self):
        p = f"{self.d.name}/DJI_0042.mp4"
        make_mp4(p, trailing=b"")
        pathlib.Path(f"{self.d.name}/DJI_0042.SRT").write_text(
            "1\n00:00:00,000 --> 00:00:01,000\n"
            "[latitude: 37.7749] [longitude: -122.4194] "
            "[rel_alt: 42.3]\n")
        pathlib.Path(f"{self.d.name}/OTHER.SRT").write_text(
            "[latitude: 1] [longitude: 2]\n")
        f = video_facts(p)
        self.assertIn("telemetry_gps_sidecar", f["metadata_leaks"])
        self.assertEqual(f["leak_rank"], 4)
        self.assertEqual([sc["extension"] for sc in f["sidecars"]],
                         ["srt"])
        self.assertNotIn("37.7749", repr(f))

    def test_plain_subtitle_and_proxy_sidecars_rank2(self):
        p = f"{self.d.name}/clip.mp4"
        make_mp4(p, trailing=b"")
        pathlib.Path(f"{self.d.name}/clip.srt").write_text(
            "1\n00:00:00,000 --> 00:00:01,000\nhello world\n")
        pathlib.Path(f"{self.d.name}/clip.LRV").write_bytes(b"\x00" * 10)
        f = video_facts(p)
        kinds = {sc["kind"]: sc["rank"] for sc in f["sidecars"]}
        self.assertEqual(kinds, {"subtitle_sidecar": 2,
                                 "proxy_video_sidecar": 2})
        self.assertNotIn("telemetry_gps_sidecar",
                         f["metadata_leaks"])

    def test_strip_warns_gps_sidecar_beside_original(self):
        p = f"{self.d.name}/flight.mp4"
        make_mp4(p, trailing=b"")
        pathlib.Path(f"{self.d.name}/flight.gpx").write_text(
            "<gpx><trk><trkseg><trkpt lat='1' lon='2'/></trkseg>"
            "</trk></gpx>")
        r = strip_video_metadata(p, f"{self.d.name}/clean.mp4")
        self.assertTrue(any("GPS sidecar" in w
                            for w in r["warnings"]))
        # clean.mp4 has no same-stem sidecar: gate judges the file
        self.assertEqual(video_facts(
            f"{self.d.name}/clean.mp4")["sidecars"], [])


    def test_tools_registered(self):
        names = [t["name"] for t in tool_schemas()]
        self.assertIn("senses_video_facts", names)
        self.assertIn("senses_strip_video", names)
        p = f"{self.d.name}/clip.mp4"
        make_mp4(p)
        out = dispatch("senses_video_facts", {"video_path": p})
        self.assertEqual(out["format"], "mp4")
        out = dispatch("senses_strip_video",
                       {"video_path": p,
                        "output_path": f"{self.d.name}/clean.mp4"})
        self.assertTrue(out["payload_identical"])


if __name__ == "__main__":
    unittest.main()
