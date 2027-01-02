"""RPM package mirror tests: synthetic .rpm fixtures."""
import gzip
import hashlib
import io
import os
import pathlib
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses.rpm import rpm_facts, strip_rpm_metadata
from siraj_senses.sharecheck import share_check
from siraj_senses.tools import dispatch, tool_schemas

PACKAGER = "Jane Builder <jane@buildhost.example>"
FILES = [("/usr/bin/mypkg", b"#!/bin/sh\necho hi\n", 0o100755),
         ("/etc/mypkg.conf", b"key=value\n", 0o100644)]


def _header(entries):
    """entries: (tag, type, count, raw store bytes)."""
    store, index = bytearray(), []
    sizes = {2: 1, 3: 2, 4: 4, 5: 8}
    for tag, typ, count, raw in entries:
        while len(store) % sizes.get(typ, 1):
            store.append(0)
        index.append((tag, typ, len(store), count))
        store += raw
    out = bytearray(b"\x8e\xad\xe8\x01" + b"\x00" * 4)
    out += struct.pack(">II", len(index), len(store))
    for tag, typ, offset, count in index:
        out += struct.pack(">IIII", tag, typ, offset, count)
    return bytes(out + store)


def _s(text):
    return text.encode() + b"\x00"


def _arr(texts):
    return b"".join(_s(t) for t in texts)


def _ints(vals):
    return b"".join(struct.pack(">I", v) for v in vals)


def _cpio(files, uid=1000, mtime=1765000000):
    out = bytearray()
    for ino, (name, body, mode) in enumerate(files, start=1):
        raw_name = ("." + name).encode() + b"\x00"
        fields = (ino, mode, uid, uid, 1, mtime, len(body),
                  0, 0, 0, 0, len(raw_name), 0)
        out += b"070701" + b"".join(
            f"{v:08x}".encode() for v in fields)
        out += raw_name
        out += b"\x00" * (-(110 + len(raw_name)) % 4)
        out += body
        out += b"\x00" * (-len(body) % 4)
    raw_name = b"TRAILER!!!\x00"
    fields = (0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(raw_name), 0)
    out += b"070701" + b"".join(
        f"{v:08x}".encode() for v in fields)
    out += raw_name
    out += b"\x00" * (-(110 + len(raw_name)) % 4)
    return bytes(out)


def build(signed=False, diverge=False, sensitive=False,
          compressor="gzip"):
    files = list(FILES)
    if sensitive:
        files.append(("/etc/mypkg/.env", b"TOKEN=x\n",
                      0o100600))
    digests = [hashlib.sha256(body).hexdigest()
               for _n, body, _m in files]
    if diverge:
        digests[1] = "0" * 64
    basenames = [n.rsplit("/", 1)[1] for n, _b, _m in files]
    dirnames = sorted({n.rsplit("/", 1)[0] + "/"
                       for n, _b, _m in files})
    if diverge:
        basenames.append("ghost.txt")
        dirnames.append("/usr/share/")
    dirindexes = [dirnames.index(n.rsplit("/", 1)[0] + "/")
                  for n, _b, _m in files]
    if diverge:
        dirindexes.append(len(dirnames) - 1)
    n = len(basenames)
    postin = ("#!/bin/sh\ncp /home/jane/secret.cfg /etc/\n"
              "curl https://example.org/hook\n")
    main = _header([
        (1000, 6, 1, _s("mypkg")),
        (1001, 6, 1, _s("1.0")),
        (1002, 6, 1, _s("1")),
        (1006, 4, 1, _ints([1765000000])),
        (1007, 6, 1, _s("jane-laptop")),
        (1015, 6, 1, _s(PACKAGER)),
        (1022, 6, 1, _s("x86_64")),
        (1024, 6, 1, _s(postin)),
        (1028, 4, n, _ints([len(b) for _x, b, _m in files]
                           + [0] * (n - len(files)))),
        (1030, 3, n, b"".join(
            struct.pack(">H", m)
            for m in [m for _x, _b, m in files]
            + [0o100644] * (n - len(files)))),
        (1034, 4, n, _ints([1765000000] * n)),
        (1035, 8, n, _arr(digests + [""] * (n - len(files)))),
        (1039, 8, n, _arr(["jane"] * n)),
        (1040, 8, n, _arr(["jane"] * n)),
        (1044, 6, 1, _s("mypkg-1.0-1.src.rpm")),
        (1080, 4, 1, _ints([1765000000])),
        (1081, 8, 1, _arr([PACKAGER])),
        (1082, 8, 1, _arr(["- release"])),
        (1094, 6, 1, _s("jane-laptop 1765000000")),
        (1116, 4, n, _ints(dirindexes)),
        (1117, 8, n, _arr(basenames)),
        (1118, 8, len(dirnames), _arr(dirnames)),
        (1124, 6, 1, _s("cpio")),
        (1125, 6, 1, _s(compressor)),
        (5011, 4, 1, _ints([8])),
    ])
    raw = _cpio(files)
    if compressor == "gzip":
        buf = io.BytesIO()
        with gzip.GzipFile(fileobj=buf, mode="wb",
                           mtime=1765000000) as gz:
            gz.write(raw)
        payload = buf.getvalue()
    else:
        payload = raw
    body = main + payload
    sig_entries = [
        (1000, 4, 1, _ints([len(body)])),
        (1004, 7, 16, hashlib.md5(body).digest()),
        (273, 6, 1, _s(hashlib.sha256(main).hexdigest())),
    ]
    if signed:
        sig_entries.append((1005, 7, 8, b"\x99\x01fake-key"))
    sig = _header(sig_entries)
    lead = bytearray(96)
    lead[0:4] = b"\xed\xab\xee\xdb"
    lead[4], lead[5] = 3, 0
    lead[10:15] = b"mypkg"
    out = bytes(lead) + sig
    out += b"\x00" * (-len(out) % 8)
    return out + body


class RpmContainerTest(unittest.TestCase):
    def _write(self, blob, name="mypkg.rpm"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = os.path.join(tmp.name, name)
        with open(path, "wb") as f:
            f.write(blob)
        return path

    def test_facts_census_presence_only(self):
        facts = rpm_facts(self._write(build()))
        self.assertEqual(facts["format"], "rpm")
        self.assertEqual(facts["share_gate"],
                         "do_not_share_as_is")
        leaks = facts["metadata_leaks"]
        for kind in ("build_host_named", "packager_identity",
                     "build_cookie_host_and_time",
                     "changelog_author_emails",
                     "scriptlet_home_paths",
                     "scriptlet_network_fetches",
                     "file_owner_names", "cpio_owner_ids"):
            self.assertIn(kind, leaks)
        census = facts["metadata_census"]
        self.assertEqual(census["header_files"], 2)
        self.assertEqual(census["payload_files"], 2)
        self.assertEqual(census["digest_mismatches"], 0)
        self.assertFalse(census["signed"])
        # Presence-only: no identity value is ever echoed.
        self.assertNotIn("jane", str(facts).lower())
        self.assertNotIn("buildhost", str(facts).lower())

    def test_divergence_and_sensitive_rank(self):
        facts = rpm_facts(self._write(
            build(diverge=True, sensitive=True)))
        leaks = facts["metadata_leaks"]
        self.assertIn("header_files_missing_from_payload",
                      leaks)
        self.assertIn(
            "file_digest_mismatch_edited_after_build", leaks)
        self.assertIn("sensitive_payload_file", leaks)
        census = facts["metadata_census"]
        self.assertEqual(census["header_only_files"], 1)
        self.assertEqual(census["digest_mismatches"], 1)
        self.assertEqual(census["sensitive_payload_files"], 1)

    def test_strip_scrubs_and_proves_payload(self):
        path = self._write(build())
        out = path + ".clean.rpm"
        result = strip_rpm_metadata(path, out)
        self.assertTrue(result["payload_contents_identical"])
        after = result["facts_after"]
        for kind in ("build_host_named", "packager_identity",
                     "build_cookie_host_and_time",
                     "changelog_author_emails",
                     "scriptlet_home_paths", "file_owner_names",
                     "cpio_owner_ids", "cpio_build_times",
                     "file_build_times", "build_time_stamped"):
            self.assertNotIn(kind, after["metadata_leaks"])
        # The fetch is kept and stays a named warning.
        self.assertIn("scriptlet_network_fetches",
                      after["metadata_leaks"])
        with open(out, "rb") as f:
            blob = f.read()
        self.assertNotIn(b"jane", blob.lower())
        self.assertNotIn(b"buildhost", blob.lower())

    def test_signed_and_unknown_refused(self):
        signed = self._write(build(signed=True))
        self.assertTrue(
            rpm_facts(signed)["metadata_census"]["signed"])
        with self.assertRaises(ValueError):
            strip_rpm_metadata(signed, signed + ".out")
        junk = self._write(b"not a package", "junk.rpm")
        self.assertEqual(rpm_facts(junk)["format"], "unknown")
        with self.assertRaises(ValueError):
            strip_rpm_metadata(junk, junk + ".out")

    def test_share_check_routes_by_magic(self):
        lying = self._write(build(), "photo.jpg")
        result = share_check(lying)
        self.assertEqual(result["detected_format"], "rpm")
        self.assertEqual(result["family"], "rpm")
        self.assertEqual(result["routed_to"],
                         "senses_rpm_facts")
        self.assertTrue(result["extension_mismatch"])
        self.assertEqual(result["verdict"],
                         "do_not_share_as_is")

    def test_tools_and_cli_surface(self):
        names = {t["name"] for t in tool_schemas()}
        self.assertIn("senses_rpm_facts", names)
        self.assertIn("senses_strip_rpm", names)
        path = self._write(build())
        facts = dispatch("senses_rpm_facts",
                         {"package_path": path})
        self.assertEqual(facts["format"], "rpm")
        stripped = dispatch(
            "senses_strip_rpm",
            {"package_path": path,
             "output_path": path + ".clean"})
        self.assertTrue(
            stripped["payload_contents_identical"])


if __name__ == "__main__":
    unittest.main()
