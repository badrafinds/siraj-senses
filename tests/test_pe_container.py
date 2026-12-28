import pathlib, struct, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.pe import pe_facts, strip_pe_metadata

def build(pdb=b"C:\\Users\\alice\\source\\secretproj\\app.pdb",
          signed=False, overlay=b"", version=True, rich=True):
    pe_off = 0x80
    opt_size = 240
    sec_off = pe_off + 4 + 20 + opt_size
    headers_end = sec_off + 2 * 40
    text_ptr, text_size = 0x200, 0x200
    rdata_ptr, rdata_size = 0x400, 0x400
    text_rva, rdata_rva = 0x1000, 0x2000
    # rdata layout: debug entries 3*28, codeview, checksum, embedded,
    # version blob, home string
    dbg_off = rdata_ptr
    cv = b"RSDS" + bytes(range(16)) + struct.pack("<I", 3) + pdb + b"\x00"
    cv_off = dbg_off + 84
    chk = b"SHA256\x00" + bytes(range(32))
    chk_off = cv_off + len(cv)
    emb = b"MPDB" + b"\x78\x9c" + b"embedded-symbols" * 4
    emb_off = chk_off + len(chk)
    ver = b""
    if version:
        for key in ("CompanyName", "OriginalFilename", "Comments"):
            ver += key.encode("utf-16-le") + b"\x00\x00" + \
                "Acme Alice".encode("utf-16-le") + b"\x00\x00"
    ver_off = emb_off + len(emb)
    home = b"assert failed C:\\Users\\alice\\secretproj\\main.c:42\x00"
    home_off = ver_off + len(ver)
    data = bytearray(rdata_ptr + rdata_size)
    data[0:2] = b"MZ"
    struct.pack_into("<I", data, 0x3c, pe_off)
    if rich:
        key = 0x12345678
        words = [0x536e6144, 0, 0, 0, (1 << 16) | 0x0102, 5,
                 (2 << 16) | 0x0304, 2]
        blob = b"".join(struct.pack("<I", w ^ key) for w in words)
        data[0x40:0x40 + len(blob)] = blob
        data[0x40 + len(blob):0x40 + len(blob) + 4] = b"Rich"
        struct.pack_into("<I", data, 0x44 + len(blob), key)
    data[pe_off:pe_off + 4] = b"PE\x00\x00"
    coff = pe_off + 4
    struct.pack_into("<HHIIIHH", data, coff, 0x8664, 2,
                     1700000000, 0, 0, opt_size, 0x2022)
    opt = coff + 20
    struct.pack_into("<HBB", data, opt, 0x20b, 14, 29)
    struct.pack_into("<I", data, opt + 64, 0xdeadbeef)
    struct.pack_into("<I", data, opt + 108, 16)
    dirs = opt + 112
    def set_dir(i, rva, size):
        struct.pack_into("<II", data, dirs + i * 8, rva, size)
    set_dir(2, rdata_rva + (ver_off - rdata_ptr), len(ver))
    set_dir(6, rdata_rva, 84)
    cert = b""
    if signed:
        cert = struct.pack("<IHH", 16, 0x200, 0x2) + b"PKCS7SIG"
        set_dir(4, len(data), len(cert))
    for i, (name, rva, ptr, size) in enumerate((
            (b".text", text_rva, text_ptr, text_size),
            (b".rdata", rdata_rva, rdata_ptr, rdata_size))):
        at = sec_off + i * 40
        data[at:at + len(name)] = name
        struct.pack_into("<IIII", data, at + 8, size, rva, size, ptr)
    data[text_ptr:text_ptr + 4] = b"\x48\x31\xc0\xc3"
    entries = [(1700000100, 2, len(cv), cv_off),
               (1700000200, 19, len(chk), chk_off),
               (1700000300, 17, len(emb), emb_off)]
    for i, (ts, dtype, size, ptr) in enumerate(entries):
        struct.pack_into("<IIHHIIII", data, dbg_off + i * 28, 0, ts,
                         0, 0, dtype, size,
                         rdata_rva + (ptr - rdata_ptr), ptr)
    data[cv_off:cv_off + len(cv)] = cv
    data[chk_off:chk_off + len(chk)] = chk
    data[emb_off:emb_off + len(emb)] = emb
    data[ver_off:ver_off + len(ver)] = ver
    data[home_off:home_off + len(home)] = home
    return bytes(data) + cert + overlay

class PeContainer(unittest.TestCase):
    def _write(self, d, blob, name="app.exe"):
        p = f"{d}/{name}"
        pathlib.Path(p).write_bytes(blob)
        return p

    def test_pdb_home_path_rank4_never_echoed(self):
        with tempfile.TemporaryDirectory() as d:
            f = pe_facts(self._write(d, build()))
            self.assertEqual(f["format"], "pe")
            self.assertEqual(f["share_gate"], "do_not_share_as_is")
            self.assertIn("pdb_path_home_user", f["metadata_leaks"])
            self.assertEqual(
                f["metadata_census"]["pdb_path_class"], "home_user")
            self.assertNotIn("alice", repr(f))
            self.assertNotIn("secretproj", repr(f))

    def test_witnesses_rich_embedded_version_divergence(self):
        with tempfile.TemporaryDirectory() as d:
            f = pe_facts(self._write(d, build()))
            for leak in ("rich_toolchain_header",
                         "embedded_portable_pdb",
                         "pdb_checksum_correlation",
                         "pdb_guid_correlation",
                         "version_resource_freetext",
                         "timestamp_witness_divergence",
                         "home_path_strings", "link_timestamp"):
                self.assertIn(leak, f["metadata_leaks"], leak)
            self.assertGreaterEqual(
                f["metadata_census"]["rich_header_entries"], 1)

    def test_strip_blanks_witnesses_payload_proven(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._write(d, build(version=False))
            out = f"{d}/clean.exe"
            r = strip_pe_metadata(p, out)
            self.assertTrue(r["payload_identical"])
            self.assertEqual(r["verdict"], "clean")
            after = pe_facts(out)
            self.assertNotIn("alice",
                             pathlib.Path(out).read_bytes()
                             .decode("latin1"))
            self.assertEqual(after["leak_rank"], 0)
            self.assertIn("pdb_path_home_user",
                          r["properties_dropped"])

    def test_signed_refused_and_overlay_warned(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._write(d, build(signed=True))
            f = pe_facts(p)
            self.assertIn("authenticode_signer_certificate",
                          f["metadata_leaks"])
            with self.assertRaises(ValueError):
                strip_pe_metadata(p, f"{d}/x.exe")
            p2 = self._write(d, build(overlay=b"APPENDED" * 8),
                             "b.exe")
            r = strip_pe_metadata(p2, f"{d}/y.exe")
            self.assertEqual(r["verdict"], "inspect_output")
            self.assertTrue(any("overlay" in w
                                for w in r["warnings"]))

    def test_ci_and_filename_pdb_classes(self):
        with tempfile.TemporaryDirectory() as d:
            f = pe_facts(self._write(
                d, build(pdb=b"D:\\a\\proj\\app.pdb",
                         version=False, rich=False), "ci.dll"))
            self.assertEqual(
                f["metadata_census"]["pdb_path_class"],
                "ci_workspace")
            f2 = pe_facts(self._write(
                d, build(pdb=b"app.pdb", version=False,
                         rich=False), "n.dll"))
            self.assertEqual(
                f2["metadata_census"]["pdb_path_class"],
                "filename_only")

    def test_unknown_and_extension_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            f = pe_facts(self._write(d, b"not a pe at all", "x.exe"))
            self.assertEqual(f["format"], "unknown")
            f2 = pe_facts(self._write(d, build(), "photo.jpg"))
            self.assertTrue(f2["extension_mismatch"])

if __name__ == "__main__":
    unittest.main()
