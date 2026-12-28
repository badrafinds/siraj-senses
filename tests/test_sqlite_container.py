"""SQLite mirror: DELETE is not erasure, measured not assumed."""
import os
import pathlib
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import sqlite_facts, strip_sqlite_metadata
from siraj_senses.tools import dispatch, tool_schemas

SECRET = "deleted-secret-row-content-0123456789"


def make_db(path, wal=False):
    con = sqlite3.connect(path)
    con.execute("PRAGMA secure_delete=OFF")
    if wal:
        con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA application_id=424242")
    con.execute("PRAGMA user_version=7")
    con.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
    for i in range(60):
        con.execute("INSERT INTO notes VALUES (?, ?)",
                    (i, SECRET + str(i) * 20))
    con.commit()
    con.execute("DELETE FROM notes WHERE id >= 5")
    con.commit()
    return con


class SqliteMirror(unittest.TestCase):
    def test_deleted_remnants_censused_presence_only(self):
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/app.db"
            make_db(p).close()
            f = sqlite_facts(p)
            self.assertEqual(f["format"], "sqlite")
            self.assertEqual(f["share_gate"], "do_not_share_as_is")
            self.assertIn("application_fingerprint",
                          f["metadata_leaks"])
            remnant = (f["census"]["freelist_remnant_nonzero_bytes"]
                       + f["census"]["freeblock_remnant_nonzero_bytes"]
                       + f["census"]
                       ["unallocated_remnant_nonzero_bytes"])
            self.assertGreater(remnant, 0)
            self.assertNotIn(SECRET, str(f))
            self.assertNotIn("424242", str(f))

    def test_strip_rebuilds_live_rows_only(self):
        with tempfile.TemporaryDirectory() as d:
            p, out = f"{d}/app.db", f"{d}/clean.db"
            make_db(p).close()
            r = strip_sqlite_metadata(p, out)
            self.assertEqual(r["verdict"], "stripped")
            self.assertTrue(r["schema_and_row_counts_identical"])
            self.assertEqual(r["rows_total"], 5)
            self.assertNotIn("freelist_deleted_content_remnant",
                             r["output"]["metadata_leaks"])
            self.assertNotIn("application_fingerprint",
                             r["output"]["metadata_leaks"])
            raw = pathlib.Path(out).read_bytes()
            self.assertNotIn((SECRET + "599").encode(), raw)

    def test_wal_sidecar_named_and_strip_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/app.db"
            con = make_db(p, wal=True)
            try:
                f = sqlite_facts(p)
                self.assertTrue(f["census"]["wal_mode"])
                if os.path.exists(p + "-wal") and \
                        os.path.getsize(p + "-wal"):
                    self.assertIn("wal_sidecar_uncheckpointed_rows",
                                  f["metadata_leaks"])
                    with self.assertRaises(ValueError):
                        strip_sqlite_metadata(p, f"{d}/clean.db")
            finally:
                con.close()

    def test_unknown_and_tools(self):
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/x.db"
            pathlib.Path(p).write_bytes(b"not a database at all")
            f = sqlite_facts(p)
            self.assertEqual(f["share_gate"],
                             "unknown_format_inspect_first")
            names = [t["name"] for t in tool_schemas()]
            self.assertIn("senses_sqlite_facts", names)
            self.assertIn("senses_strip_sqlite", names)
            out = dispatch("senses_sqlite_facts", {"db_path": p})
            self.assertEqual(out["format"], "unknown")


if __name__ == "__main__":
    unittest.main()
