"""ELF container mirror: builder-identity census + strip."""
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from siraj_senses.elf import elf_facts, strip_elf_metadata
from siraj_senses import dispatch, tool_schemas


def build(overlay=b"", e_type=2):
    """Synthetic ELF64 LE: .text, .comment, .debug_info with a
    home path, .symtab, build-id note, dynamic RPATH, shstrtab."""
    text = b"\x55\x48\x89\xe5\x31\xc0\x5d\xc3" + b"\x90" * 8
    comment = b"GCC: (Debian 12.2.0) 12.2.0\x00"
    debug = b"\x04\x00/home/alicebuilder/project/main.c\x00" \
            b"/home/alicebuilder/project\x00"
    symtab = b"\x01\x00\x00\x00" + b"\x00" * 20
    buildid_desc = bytes(range(20))
    note = struct.pack("<III", 4, len(buildid_desc), 3) + \
        b"GNU\x00" + buildid_desc
    dyn = struct.pack("<qQ", 15, 0) + struct.pack("<qQ", 1, 0) + \
        struct.pack("<qQ", 0, 0)          # RPATH, NEEDED, NULL
    bodies = [(".text", 1, 0x6, text),
              (".comment", 1, 0x30, comment),
              (".debug_info", 1, 0, debug),
              (".symtab", 2, 0, symtab),
              (".note.gnu.build-id", 7, 0x2, note),
              (".dynamic", 6, 0x3, dyn)]
    shstr = b"\x00"
    name_idx = {}
    for name, _t, _f, _b in bodies + [(".shstrtab", 3, 0, b"")]:
        name_idx[name] = len(shstr)
        shstr += name.encode() + b"\x00"
    ehsize, phentsize, shentsize = 64, 56, 64
    phnum = 2
    off = ehsize + phnum * phentsize
    placed = []
    for name, s_type, flags, body in bodies:
        placed.append((name, s_type, flags, off, body))
        off += len(body)
    shstr_off = off
    off += len(shstr)
    shoff = off
    shnum = len(bodies) + 2          # null + bodies + shstrtab
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\x00" * 8
    header = ident + struct.pack(
        "<HHIQQQIHHHHHH", e_type, 62, 1, 0x401000, ehsize, shoff,
        0, ehsize, phentsize, phnum, shentsize, shnum, shnum - 1)
    phdrs = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000,
                        shoff, shoff, 0x1000)
    dyn_off = [p[3] for p in placed if p[0] == ".dynamic"][0]
    phdrs += struct.pack("<IIQQQQQQ", 2, 6, dyn_off, 0, 0,
                         len(dyn), len(dyn), 8)
    out = bytearray(header + phdrs)
    for _n, _t, _f, o, body in placed:
        assert len(out) == o
        out += body
    out += shstr
    assert len(out) == shoff
    out += b"\x00" * shentsize
    for name, s_type, flags, o, body in placed:
        out += struct.pack("<IIQQQQIIQQ", name_idx[name], s_type,
                           flags, 0, o, len(body), 0, 0, 1, 0)
    out += struct.pack("<IIQQQQIIQQ", name_idx[".shstrtab"], 3, 0,
                       0, shstr_off, len(shstr), 0, 0, 1, 0)
    return bytes(out) + overlay


class ElfContainer(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "prog")
        with open(self.path, "wb") as f:
            f.write(build(overlay=b"OVERLAY!"))

    def tearDown(self):
        self.dir.cleanup()

    def test_census_presence_only(self):
        f = elf_facts(self.path)
        self.assertEqual(f["format"], "elf")
        self.assertEqual(f["share_gate"], "do_not_share_as_is")
        for leak in ("builder_home_path_in_debug",
                     "dwarf_debug_sections",
                     "compiler_version_comment",
                     "local_symbol_table",
                     "gnu_build_id_join_key",
                     "dt_rpath_builder_dirs",
                     "appended_bytes_after_elf"):
            self.assertIn(leak, f["metadata_leaks"])
        self.assertEqual(f["trailing_bytes"], 8)
        self.assertNotIn("alicebuilder", repr(f))
        self.assertNotIn("Debian", repr(f))

    def test_strip_blanks_identity_keeps_code(self):
        out = os.path.join(self.dir.name, "clean")
        r = strip_elf_metadata(self.path, out)
        self.assertTrue(r["payload_identical"])
        for leak in ("builder_home_path_in_debug",
                     "compiler_version_comment",
                     "local_symbol_table",
                     "gnu_build_id_join_key"):
            self.assertIn(leak, r["properties_dropped"])
            self.assertNotIn(leak, r["leaks_after"])
        # RPATH + overlay kept and warned, never called clean.
        self.assertEqual(r["verdict"], "inspect_output")
        self.assertTrue(any("RPATH" in w for w in r["warnings"]))
        with open(out, "rb") as fh:
            blob = fh.read()
        self.assertNotIn(b"alicebuilder", blob)
        self.assertIn(b"\x55\x48\x89\xe5", blob)
        self.assertEqual(len(blob), os.path.getsize(self.path))

    def test_core_dump_refused(self):
        core = os.path.join(self.dir.name, "core")
        with open(core, "wb") as f:
            f.write(build(e_type=4))
        f = elf_facts(core)
        self.assertIn("core_dump_memory_image", f["metadata_leaks"])
        self.assertEqual(f["leak_rank"], 4)
        with self.assertRaises(ValueError):
            strip_elf_metadata(core,
                               os.path.join(self.dir.name, "x"))

    def test_not_elf_and_real_binary(self):
        junk = os.path.join(self.dir.name, "junk")
        with open(junk, "wb") as f:
            f.write(b"hello world, not a binary")
        self.assertEqual(elf_facts(junk)["format"], "unknown")
        with self.assertRaises(ValueError):
            strip_elf_metadata(junk,
                               os.path.join(self.dir.name, "y"))
        real = sys.executable
        with open(real, "rb") as fh:
            if fh.read(4) == b"\x7fELF":
                f = elf_facts(real)
                self.assertEqual(f["format"], "elf")
                self.assertIn(f["metadata_census"]["machine"],
                              ("x86-64", "aarch64", "arm", "other"))

    def test_tools_wired(self):
        names = [t["name"] for t in tool_schemas()]
        self.assertIn("senses_elf_facts", names)
        self.assertIn("senses_strip_elf", names)
        got = dispatch("senses_elf_facts",
                       {"binary_path": self.path})
        self.assertEqual(got["format"], "elf")


if __name__ == "__main__":
    unittest.main()
