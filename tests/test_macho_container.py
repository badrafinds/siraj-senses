import pathlib, struct, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses.macho import macho_facts, strip_macho_metadata

def _pad8(b):
    return b + b"\x00" * (-len(b) % 8)

def _str_cmd(cmd, s, extra=b""):
    body = struct.pack("<II", cmd, 0) + struct.pack("<I", 12 + len(extra)) \
        + extra + s + b"\x00"
    body = _pad8(body)
    return struct.pack("<II", cmd, len(body)) + body[8:]

def _signature(adhoc=False, team=b"TEAMID1234", entitlements=True,
               cms=True):
    ident = b"com.example.secretapp\x00"
    cd_len = 88 + len(ident) + len(team) + 1
    cd = bytearray(cd_len)
    struct.pack_into(">IIIIII", cd, 0, 0xFADE0C02, cd_len,
                     0x20400, 0x2 if adhoc else 0x10000, 0, 88)
    struct.pack_into(">I", cd, 48, 88 + len(ident))
    cd[88:88 + len(ident)] = ident
    cd[88 + len(ident):88 + len(ident) + len(team) + 1] = team + b"\x00"
    blobs = [(0, bytes(cd))]
    if entitlements:
        xml = (b'<?xml version="1.0"?><plist><dict>'
               b'<key>com.apple.security.app-sandbox</key>'
               b'<key>com.apple.developer.team-identifier</key>'
               b'</dict></plist>')
        blobs.append((5, struct.pack(">II", 0xFADE7171,
                                     8 + len(xml)) + xml))
    if cms:
        blobs.append((0x10000, struct.pack(">II", 0xFADE0B01, 16)
                      + b"cms-cert"))
    header = 12 + 8 * len(blobs)
    out = bytearray(header)
    struct.pack_into(">III", out, 0, 0xFADE0CC0, 0, len(blobs))
    for i, (slot, blob) in enumerate(blobs):
        struct.pack_into(">II", out, 12 + i * 8, slot, len(out))
        out += blob
    struct.pack_into(">I", out, 4, len(out))
    return bytes(out)

def build(signed=False, adhoc=False, uuid=True,
          rpath=b"/Users/alice/secretproj/build",
          kind=2, overlay=b"", cpu=0x0100000C):
    cmds = []
    # __TEXT segment with __text + __cstring sections
    seg = bytearray(72 + 2 * 80)
    struct.pack_into("<II", seg, 0, 0x19, len(seg))
    seg[8:14] = b"__TEXT"
    struct.pack_into("<QQQQ", seg, 24, 0x100000000, 0x4000, 0, 0x4000)
    struct.pack_into("<I", seg, 64, 2)
    for i, sect in enumerate((b"__text", b"__cstring")):
        at = 72 + i * 80
        seg[at:at + len(sect)] = sect
        seg[at + 16:at + 22] = b"__TEXT"
    cmds.append(bytes(seg))
    if uuid:
        cmds.append(struct.pack("<II", 0x1B, 24) + bytes(range(16)))
    if rpath:
        cmds.append(_str_cmd(0x8000001C, rpath))
    cmds.append(_str_cmd(0xC, b"/usr/lib/libSystem.B.dylib",
                         struct.pack("<III", 2, 0x10000, 0x10000)))
    cmds.append(_str_cmd(0xC, b"/Users/alice/secretproj/libPriv.dylib",
                         struct.pack("<III", 2, 0x10000, 0x10000)))
    cmds.append(struct.pack("<IIIIII", 0x32, 32, 1, 0xE0000,
                            0xE0500, 1) + struct.pack("<II", 3, 0x10000))
    cmds.append(struct.pack("<IIQ", 0x2A, 16, 0x12345))
    # symtab placeholder, patched below
    symtab_at = sum(len(c) for c in cmds)
    cmds.append(b"\x00" * 24)
    cmds.append(struct.pack("<IIIIII", 0xB, 72, 0, 2, 2, 1)
                + b"\x00" * 48)
    sig_at = None
    if signed:
        sig_at = sum(len(c) for c in cmds)
        cmds.append(b"\x00" * 16)
    sizeofcmds = sum(len(c) for c in cmds)
    header = struct.pack("<IIIIIIII", 0xFEEDFACF, cpu, 0, kind,
                         len(cmds), sizeofcmds, 0, 0)
    body_at = 32 + sizeofcmds
    home = b"assert /Users/alice/secretproj/main.c:42\x00"
    strtab = b"\x00_secret_helper\x00main\x00"
    symoff = body_at + len(home)
    nlist = b""
    for strx, ntype in ((1, 0x0E), (16, 0x0F), (1, 0x64)):
        nlist += struct.pack("<IBBH Q".replace(" ", ""), strx,
                             ntype, 1, 0, 0x100000F00)
    stroff = symoff + len(nlist)
    data = bytearray(header + b"".join(cmds) + home + nlist + strtab)
    struct.pack_into("<IIIIII", data, 32 + symtab_at, 0x2, 24,
                     symoff, 3, stroff, len(strtab))
    if signed:
        sig = _signature(adhoc=adhoc)
        struct.pack_into("<IIII", data, 32 + sig_at, 0x1D, 16,
                         len(data), len(sig))
        data += sig
    # __TEXT filesize covers the whole file
    struct.pack_into("<Q", data, 32 + 48, len(data))
    return bytes(data) + overlay

def build_fat():
    a, b = build(signed=True), build(signed=False, uuid=False,
                                     cpu=0x01000007)
    off_a = 8 + 2 * 20
    off_b = off_a + len(a)
    out = bytearray(struct.pack(">II", 0xCAFEBABE, 2))
    out += struct.pack(">IIIII", 0x0100000C, 0, off_a, len(a), 0)
    out += struct.pack(">IIIII", 0x01000007, 0, off_b, len(b), 0)
    return bytes(out) + a + b

class MachoMirror(unittest.TestCase):
    def _write(self, d, data, name="app"):
        p = f"{d}/{name}"
        pathlib.Path(p).write_bytes(data)
        return p

    def test_census_presence_only(self):
        with tempfile.TemporaryDirectory() as d:
            f = macho_facts(self._write(d, build()))
            self.assertEqual(f["format"], "macho")
            self.assertEqual(f["share_gate"], "do_not_share_as_is")
            c = f["metadata_census"]
            self.assertEqual(c["cpu"], "arm64")
            self.assertTrue(c["uuid_present"])
            self.assertEqual(c["rpath_classes"], ["home_user"])
            self.assertEqual(c["nonstandard_install_names"], 1)
            self.assertEqual(c["symbol_count"], 3)
            self.assertEqual(c["stab_debug_symbols"], 1)
            self.assertEqual(c["local_symbol_count"], 2)
            self.assertIn("rpath_home_user", f["metadata_leaks"])
            self.assertIn("home_path_strings", f["metadata_leaks"])
            blob = repr(f)
            self.assertNotIn("alice", blob)
            self.assertNotIn("secretproj", blob)
            self.assertNotIn("_secret_helper", blob)

    def test_signed_signature_census_and_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._write(d, build(signed=True))
            f = macho_facts(p)
            c = f["metadata_census"]
            self.assertTrue(c["signed"])
            self.assertTrue(c["team_id_present"])
            self.assertTrue(c["entitlements_present"])
            self.assertEqual(c["entitlement_key_occurrences"], 2)
            self.assertTrue(c["cms_signature_present"])
            self.assertNotIn("TEAMID1234", repr(f))
            with self.assertRaises(ValueError):
                strip_macho_metadata(p, f"{d}/clean")

    def test_adhoc_beside_team_is_divergence(self):
        with tempfile.TemporaryDirectory() as d:
            f = macho_facts(self._write(d, build(signed=True,
                                                 adhoc=True)))
            self.assertTrue(f["metadata_census"]
                            ["adhoc_signature_beside_team_id"])
            self.assertIn("signature_story_divergence",
                          f["metadata_leaks"])

    def test_strip_blanks_and_proves(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._write(d, build())
            out = f"{d}/clean"
            r = strip_macho_metadata(p, out)
            self.assertTrue(r["payload_identical"])
            self.assertIn("uuid_dsym_correlation",
                          r["properties_dropped"])
            self.assertIn("rpath_home_user", r["properties_dropped"])
            after = macho_facts(out)
            self.assertNotIn("alice", repr(after))
            self.assertNotIn("uuid_present",
                             after["metadata_census"])
            # dylib install name kept + warned, honestly
            self.assertTrue(any("install names kept" in w
                                for w in r["warnings"]))

    def test_fat_slice_divergence(self):
        with tempfile.TemporaryDirectory() as d:
            f = macho_facts(self._write(d, build_fat()))
            c = f["metadata_census"]
            self.assertTrue(c["fat"])
            self.assertEqual(c["slice_count"], 2)
            self.assertIn("signed", c["slice_divergence"])
            self.assertIn("uuid", c["slice_divergence"])
            self.assertIn("fat_slice_divergence",
                          f["metadata_leaks"])

    def test_core_and_unknown_and_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            f = macho_facts(self._write(d, build(kind=4)))
            self.assertIn("core_memory_dump", f["metadata_leaks"])
            with self.assertRaises(ValueError):
                strip_macho_metadata(f"{d}/app", f"{d}/x")
            f2 = macho_facts(self._write(d, b"not macho", "x.bin"))
            self.assertEqual(f2["format"], "unknown")
            f3 = macho_facts(self._write(d, build(), "photo.jpg"))
            self.assertTrue(f3["extension_mismatch"])

if __name__ == "__main__":
    unittest.main()
