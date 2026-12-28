"""SQLite mirror: DELETE is not erasure.

Deleted rows survive in freelist pages, freeblocks and the
unallocated gap unless secure_delete was on -- and the file does
not record that. sqlite_facts measures nonzero remnant bytes by
walking pages manually (database never opened, content never
echoed); strip_sqlite_metadata rebuilds live rows only with
VACUUM INTO and proves schema + row counts identical.
Zero dependencies:  python3 examples/45_sqlite_mirror.py
"""
import pathlib, sqlite3, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import sqlite_facts, strip_sqlite_metadata

with tempfile.TemporaryDirectory() as d:
    p = f"{d}/app.db"
    con = sqlite3.connect(p)
    con.execute("PRAGMA secure_delete=OFF")
    con.execute("PRAGMA application_id=424242")
    con.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
    for i in range(60):
        con.execute("INSERT INTO notes VALUES (?, ?)",
                    (i, "private note " + str(i) * 30))
    con.commit()
    con.execute("DELETE FROM notes WHERE id >= 5")
    con.commit(); con.close()
    f = sqlite_facts(p)
    print(f"gate={f['share_gate']} leaks={f['metadata_leaks']}")
    print(f"freelist remnant bytes="
          f"{f['census']['freelist_remnant_nonzero_bytes']} "
          f"freeblock remnant bytes="
          f"{f['census']['freeblock_remnant_nonzero_bytes']}")
    r = strip_sqlite_metadata(p, f"{d}/clean.db")
    print(f"strip verdict={r['verdict']} rows={r['rows_total']} "
          f"identical={r['schema_and_row_counts_identical']} "
          f"output_gate={r['output']['share_gate']}")
