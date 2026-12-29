"""Debian package mirror tests: synthetic .deb fixtures."""
import gzip
import hashlib
import io
import pathlib
import tarfile

import tempfile
import unittest

from siraj_senses.deb import deb_facts, strip_deb_metadata

MAINT = "Jane Builder <jane@buildhost.example>"
CHANGELOG = (b"mypkg (1.0) stable; urgency=low\n\n"
             b"  * release\n\n -- Jane Builder "
             b"<jane@buildhost.example>  Mon, 01 Dec 2025\n")


def _tar(files, uname="jane", uid=1000, mtime=1765000000,
         extra=()):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, body in files:
            info = tarfile.TarInfo(name)
            info.size = len(body)
            info.uname = info.gname = uname
            info.uid = info.gid = uid
            info.mtime = mtime
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(body))
        for info in extra:
            info.uname = info.gname = uname
            info.uid = info.gid = uid
            info.mtime = mtime
            tar.addfile(info)
    return buf.getvalue()


def _gz(raw):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb",
                       mtime=1765000000) as gz:
        gz.write(raw)
    return buf.getvalue()


def _ar(name, body, mtime=1765000000, uid=1000):
    head = (f"{name + '/':<16}{mtime:<12}{uid:<6}{uid:<6}"
            f"{0o100644:<8o}{len(body):<10}`\n").encode()
    return head + body + (b"\n" if len(body) % 2 else b"")


def build(signed=False, diverge=False, sensitive=False):
    changelog_gz = _gz(CHANGELOG)
    data_files = [("./usr/bin/mypkg", b"#!/bin/sh\necho hi\n"),
                  ("./usr/share/doc/mypkg/changelog.gz",
                   changelog_gz),
                  ("./etc/mypkg.conf", b"key=value\n")]
    if sensitive:
        data_files.append(("./etc/mypkg/.env", b"TOKEN=x\n"))
    link = tarfile.TarInfo("./usr/share/mypkg/home-link")
    link.type = tarfile.SYMTYPE
    link.linkname = "/home/jane/build/output"
    data = _tar(data_files, extra=[link])
    md5 = "".join(
        f"{hashlib.md5(body).hexdigest()}  "
        f"{name[2:]}\n" for name, body in data_files)
    if diverge:
        md5 = md5.replace(
            hashlib.md5(b"key=value\n").hexdigest(), "0" * 32)
        md5 += f"{'1' * 32}  usr/share/ghost.txt\n"
    control = (
        "Package: mypkg\nVersion: 1.0\nArchitecture: amd64\n"
        f"Maintainer: {MAINT}\n"
        "Uploaders: Bob Helper <bob@example.org>\n"
        "Homepage: https://example.org/mypkg\n"
        "X-Build-Host: jane-laptop\n"
        "Description: demo built in /home/jane/src\n"
    ).encode()
    postinst = (b"#!/bin/sh\ncp /home/jane/secret.cfg /etc/\n"
                b"curl https://example.org/hook\n"
                b"mail jane@buildhost.example\n")
    control_tar = _tar([
        ("./control", control),
        ("./md5sums", md5.encode()),
        ("./conffiles", b"/etc/mypkg.conf\n"),
        ("./postinst", postinst)])
    parts = [b"!<arch>\n", _ar("debian-binary", b"2.0\n")]
    if signed:
        parts.append(_ar("_gpgorigin", b"sig-bytes"))
    parts.append(_ar("control.tar.gz", _gz(control_tar)))
    parts.append(_ar("data.tar.gz", _gz(data)))
    return b"".join(parts)


def _write(tmp_path, blob, name="mypkg.deb"):
    p = pathlib.Path(tmp_path) / name
    p.write_bytes(blob)
    return str(p)



class DebContainer(unittest.TestCase):
    def setUp(self):
        self._tmp=tempfile.TemporaryDirectory()
        self.tmp_path=pathlib.Path(self._tmp.name)
    def tearDown(self):
        self._tmp.cleanup()
    def test_facts_census_presence_only(self):
        tmp_path=self.tmp_path
        f = deb_facts(_write(tmp_path, build()))
        self.assertTrue(f["format"] == "deb")
        self.assertTrue(f["share_gate"] == "do_not_share_as_is")
        leaks = f["metadata_leaks"]
        for kind in ("control_maintainer_identity",
                     "control_uploaders_identity",
                     "script_home_path", "script_network_fetch",
                     "data_tar_owner_names",
                     "changelog_author_emails",
                     "symlink_into_home_directory",
                     "ar_member_build_times"):
            self.assertTrue(kind in leaks, kind)
        self.assertTrue("jane" not in str(f))
        self.assertTrue("buildhost" not in str(f))
        self.assertTrue(f["metadata_census"]["inventory_divergence"][
            "checksum_mismatch"] == 0)


    def test_inventory_divergence_ranked(self):
        tmp_path=self.tmp_path
        f = deb_facts(_write(tmp_path, build(diverge=True)))
        self.assertTrue("md5sums_checksum_mismatch" in f["metadata_leaks"])
        self.assertTrue("inventory_entry_without_file" in \
            f["metadata_leaks"])
        d = f["metadata_census"]["inventory_divergence"]
        self.assertTrue(d["checksum_mismatch"] == 1)
        self.assertTrue(d["in_md5sums_not_in_data"] == 1)


    def test_sensitive_payload_and_signed(self):
        tmp_path=self.tmp_path
        f = deb_facts(_write(tmp_path, build(sensitive=True,
                                             signed=True)))
        self.assertTrue("sensitive_payload_file" in f["metadata_leaks"])
        self.assertTrue("package_signature_member" in f["metadata_leaks"])
        self.assertTrue(f["metadata_census"]["signed"] is True)


    def test_strip_scrubs_and_realigns_md5sums(self):
        tmp_path=self.tmp_path
        src = _write(tmp_path, build())
        out = str(tmp_path / "clean.deb")
        r = strip_deb_metadata(src, out)
        self.assertTrue(r["payload_identical"] is True)
        for kind in ("control_maintainer_identity",
                     "script_home_path", "data_tar_owner_names",
                     "changelog_author_emails",
                     "ar_member_build_times"):
            self.assertTrue(kind in r["properties_dropped"], kind)
        after = deb_facts(out)
        # changelog was scrubbed, md5sums recomputed: no
        # divergence introduced by the strip itself
        d = after["metadata_census"]["inventory_divergence"]
        self.assertTrue(d["checksum_mismatch"] == 0)
        self.assertTrue("changelog_author_emails" not in \
            after["metadata_leaks"])
        self.assertTrue("jane" not in pathlib.Path(out).read_bytes() \
            .decode("latin-1"))
        # kept + warned: script fetch and home symlink
        self.assertTrue(any("network fetches" in w for w in r["warnings"]))
        self.assertTrue(any("symlink" in w for w in r["warnings"]))


    def test_strip_refuses_signed(self):
        tmp_path=self.tmp_path
        src = _write(tmp_path, build(signed=True))
        with self.assertRaisesRegex(ValueError, "signed"):
            strip_deb_metadata(src, str(tmp_path / "x.deb"))


    def test_unknown_format_and_in_place(self):
        tmp_path=self.tmp_path
        p = _write(tmp_path, b"not a package", "x.deb")
        f = deb_facts(p)
        self.assertTrue(f["format"] == "unknown")
        self.assertTrue(f["share_gate"] == "unknown_format_inspect_first")
        src = _write(tmp_path, build())
        with self.assertRaisesRegex(ValueError, "in-place"):
            strip_deb_metadata(src, src)
