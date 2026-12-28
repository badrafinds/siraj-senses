"""ISO mirror: three inventories, values never echoed."""
import pathlib
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import iso_facts, strip_iso_metadata
from siraj_senses.tools import dispatch, tool_schemas

S = 2048
DATE = bytes([126, 12, 28, 12, 0, 0, 4])  # 2026-12-28, GMT+1


def both32(v):
    return struct.pack("<I", v) + struct.pack(">I", v)


def both16(v):
    return struct.pack("<H", v) + struct.pack(">H", v)


def record(extent, size, flags, name, date=b"\x00" * 7, su=b""):
    body = bytearray()
    body += b"\x00\x00" + both32(extent) + both32(size) + date
    body += bytes([flags, 0, 0]) + both16(1)
    body += bytes([len(name)]) + name
    if len(name) % 2 == 0:
        body += b"\x00"
    body += su
    if len(body) % 2:
        body += b"\x00"
    body[0] = len(body)
    return bytes(body)


def rr(sig, body):
    return sig + bytes([4 + len(body), 1]) + body


def descriptor(dtype, root_extent, total, joliet=False, dirty=True):
    d = bytearray(b" " * S)
    d[0] = dtype
    d[1:6] = b"CD001"
    d[6] = 1
    if joliet:
        d[88:91] = b"%\x2fE"
    d[8:40] = b"LINUX".ljust(32, b" ") if dirty else b" " * 32
    d[40:72] = b"SHARE_ME".ljust(32, b" ")
    d[80:88] = both32(total)
    d[120:124] = both16(1)
    d[124:128] = both16(1)
    d[128:132] = both16(S)
    d[156:190] = record(root_extent, S, 2, b"\x00")
    if dirty:
        d[318:446] = b"ACME PERSON".ljust(128, b" ")
        d[446:574] = b"PREPARER PERSON".ljust(128, b" ")
        d[574:702] = b"GENISOIMAGE 1.1".ljust(128, b" ")
        d[813:830] = b"2026122812000000" + bytes([4])
        d[883:900] = b"tool-scribble-her"
    return bytes(d)


def build(dirty=True, extra=b""):
    total = 26
    sectors = [bytes(S)] * total
    if dirty:  # isohybrid MBR in the system area
        mbr = bytearray(S)
        mbr[510:512] = b"\x55\xaa"
        sectors[0] = bytes(mbr)
    sectors[16] = descriptor(1, 20, total, dirty=dirty)
    if dirty:
        sectors[17] = descriptor(2, 21, total, joliet=True)
        boot = bytearray(S)
        boot[0] = 0
        boot[1:6] = b"CD001"
        boot[6] = 1
        boot[7:39] = b"EL TORITO SPECIFICATION".ljust(32, b"\x00")
        struct.pack_into("<I", boot, 71, 23)
        sectors[18] = bytes(boot)
        udf = bytearray(S)
        udf[1:6] = b"NSR03"
        sectors[19] = bytes(udf)
    term = bytearray(S)
    term[0] = 255
    term[1:6] = b"CD001"
    term[6] = 1
    sectors[19 if not dirty else 20 - 1] = sectors[19]
    sectors[19] = bytes(term) if not dirty else sectors[19]
    # root (plain tree): README with Rock Ridge real name + owner
    nm = rr(b"NM", b"\x00id_rsa_backup")
    px = rr(b"PX", both32(0o100644) + both32(1) + both32(1000)
            + both32(1000) + both32(7))
    tf = rr(b"TF", bytes([0x05]) + DATE + DATE)
    root = record(20, S, 2, b"\x00") + record(20, S, 2, b"\x01")
    root += record(22, 7, 0, b"README.TXT;1",
                   DATE if dirty else b"\x00" * 7,
                   nm + px + tf if dirty else b"")
    sectors[20] = root.ljust(S, b"\x00")
    # Joliet root: the real name the plain tree hides
    jroot = record(21, S, 2, b"\x00") + record(21, S, 2, b"\x01")
    jroot += record(22, 7, 0,
                    "my password list.txt".encode("utf-16-be"),
                    DATE)
    sectors[21] = jroot.ljust(S, b"\x00")
    sectors[22] = b"PAYLOAD".ljust(S, b"\x00")
    catalog = bytearray(S)
    catalog[0] = 1
    catalog[4:28] = b"BOOT DEV PERSON".ljust(24, b"\x00")
    catalog[30:32] = b"\x55\xaa"
    catalog[32] = 0x88
    catalog[33] = 0
    struct.pack_into("<H", catalog, 38, 4)
    struct.pack_into("<I", catalog, 40, 24)
    sectors[23] = bytes(catalog)
    sectors[24] = b"BOOTIMG".ljust(S, b"\x00")
    return b"".join(sectors) + extra


class IsoMirror(unittest.TestCase):
    def write(self, data, name="share.iso"):
        d = tempfile.mkdtemp()
        p = f"{d}/{name}"
        pathlib.Path(p).write_bytes(data)
        return p

    def test_three_tree_census_values_never_echoed(self):
        p = self.write(build(extra=b"X" * 100))
        f = iso_facts(p)
        self.assertEqual(f["format"], "iso9660")
        self.assertEqual(f["share_gate"], "do_not_share_as_is")
        for leak in ("publisher_identifier",
                     "data_preparer_identifier",
                     "application_identifier", "volume_dates",
                     "volume_date_timezone",
                     "application_used_area",
                     "sensitive_name_hidden_in_other_tree",
                     "rock_ridge_uid_gid", "rock_ridge_real_names",
                     "rock_ridge_timestamps", "bootable_image",
                     "boot_manufacturer_identifier",
                     "isohybrid_mbr_partition_table",
                     "udf_tree_not_censused",
                     "appended_bytes_after_volume",
                     "recording_date_timezone"):
            self.assertIn(leak, f["metadata_leaks"], leak)
        self.assertEqual(f["metadata_census"]["joliet_level"], 3)
        self.assertEqual(f["trailing_bytes"], 100)
        blob = str(f)
        for secret in ("ACME PERSON", "PREPARER PERSON",
                       "GENISOIMAGE", "id_rsa_backup",
                       "password list", "BOOT DEV PERSON",
                       "20261228"):
            self.assertNotIn(secret, blob)

    def test_strip_blanks_and_proves_payload(self):
        p = self.write(build())
        out = p.replace("share.iso", "clean.iso")
        r = strip_iso_metadata(p, out)
        self.assertTrue(r["payload_identical"])
        self.assertEqual(pathlib.Path(p).stat().st_size,
                         pathlib.Path(out).stat().st_size)
        for gone in ("publisher_identifier",
                     "data_preparer_identifier",
                     "application_identifier", "volume_dates",
                     "application_used_area", "rock_ridge_uid_gid",
                     "rock_ridge_timestamps", "recording_dates",
                     "boot_manufacturer_identifier"):
            self.assertNotIn(gone, r["leaks_after"], gone)
            self.assertIn(gone, r["properties_dropped"], gone)
        # kept by design, warned not hidden
        self.assertIn("sensitive_name_hidden_in_other_tree",
                      r["leaks_after"])
        self.assertTrue(any("boot image kept" in w
                            for w in r["warnings"]))
        self.assertTrue(any("UDF" in w for w in r["warnings"]))
        self.assertEqual(r["verdict"], "inspect_output")

    def test_clean_image_is_clean(self):
        p = self.write(build(dirty=False))
        f = iso_facts(p)
        self.assertEqual(f["share_gate"], "clean_to_share")
        self.assertEqual(f["metadata_leaks"], [])

    def test_unknown_and_refusals(self):
        p = self.write(b"not an iso" * 100, "x.iso")
        f = iso_facts(p)
        self.assertEqual(f["format"], "unknown")
        self.assertEqual(f["share_gate"],
                         "unknown_format_inspect_first")
        with self.assertRaises(ValueError):
            strip_iso_metadata(p, p + ".out")
        good = self.write(build(dirty=False))
        with self.assertRaises(ValueError):
            strip_iso_metadata(good, good)

    def test_dispatch_and_schemas(self):
        p = self.write(build())
        names = {t["name"] for t in tool_schemas()}
        self.assertIn("senses_iso_facts", names)
        self.assertIn("senses_strip_iso", names)
        f = dispatch("senses_iso_facts", {"image_path": p})
        self.assertEqual(f["format"], "iso9660")
        r = dispatch("senses_strip_iso",
                     {"image_path": p,
                      "output_path": p + ".clean.iso"})
        self.assertTrue(r["payload_identical"])
        missing = dispatch("senses_iso_facts",
                           {"image_path": p + ".nope"})
        self.assertEqual(missing["error"], "image_not_found")

    def test_extension_mismatch_flagged(self):
        p = self.write(build(dirty=False), "share.bin")
        f = iso_facts(p)
        self.assertTrue(f["extension_mismatch"])
        self.assertIn("extension_mismatch", f["metadata_leaks"])


if __name__ == "__main__":
    unittest.main()
