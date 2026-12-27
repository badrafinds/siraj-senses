"""Example 2 — read a document, journal it, replay it later.

Needs the documents extra:  pip install -e ".[documents]"
Run from the repo root:

    PYTHONPATH=src python3 examples/02_read_and_replay.py [file]

Defaults to the committed DOCX fixture. Without the extra it prints
the honest install hint instead of fake Markdown.
"""
import pathlib
import sys
import tempfile

from siraj_senses import EventJournal, dispatch

path = sys.argv[1] if len(sys.argv) > 1 else str(
    pathlib.Path(__file__).parents[1] / "tests/fixtures/invoice.docx")

with tempfile.TemporaryDirectory() as tmp:
    db = f"{tmp}/journal.db"
    out = dispatch("senses_read_document", {
        "document_path": path, "journal_path": db, "session": "demo"})
    if "error" in out:
        print("not read:", out)
        raise SystemExit(1)
    if "markdown" not in out:
        # Degradation mirror: container facts always, conversion only
        # when MarkItDown is installed -- named hint, never fake text.
        doc = out["document"]
        print(f"facts: {doc['format']} {doc['bytes']} bytes, "
              f"parse_ready={doc['parse_ready']}")
        for missing in out.get("missing_senses", []):
            print("missing sense:", missing["sense"], "-", missing["hint"])
        print("install the [documents] extra for the full round-trip")
        raise SystemExit(0)
    print(out["markdown"])
    print("journal:", out["journal"],
          "| fusion documents:", out["fusion"]["summary"]["documents"])
    replay = EventJournal(db).replay("demo")
    print("replay document_text:",
          replay["summary"]["document_text"].replace("\n", " | "))
    assert "4,900 DZD" in replay["summary"]["document_text"]
    print("OK: read -> journal -> replay round-trip")
