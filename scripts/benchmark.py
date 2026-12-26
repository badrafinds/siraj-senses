"""CPU latency benchmarks — real measurements, never invented numbers.

Run:  PYTHONPATH=src python3 scripts/benchmark.py
With the [documents] extra installed, document conversion is measured
too; without it, that row says so instead of guessing.
Output is a Markdown table ready for docs/BENCHMARKS.md.
"""
import importlib.util
import os
import pathlib
import platform
import statistics
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))

from siraj_senses import EventJournal, Modality, SenseEvent, dispatch, fuse
from siraj_senses.adapters.ears import EnergyVad

FIXTURES = pathlib.Path(__file__).parents[1] / "tests" / "fixtures"


def bench(name, fn, runs):
    fn()  # warm-up, not timed
    samples = []
    for _ in range(runs):
        t0 = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t0) * 1000)
    return (name, runs, statistics.median(samples),
            min(samples), max(samples))


def main():
    rows = []

    events = []
    for i in range(100):
        events.append(SenseEvent(Modality.VISION, f"obj{i}", 0.9,
                                 bbox=(0.1, 0.1, 0.9, 0.9), source="bench"))
        events.append(SenseEvent(Modality.OCR, "text", 0.95,
                                 text=f"Total {i} DZD",
                                 bbox=(0.2, 0.7, 0.6, 0.8), source="bench"))
        events.append(SenseEvent(Modality.SPEECH, "speech", 1.0,
                                 text=f"segment {i}", start=i * 1.0,
                                 end=i * 1.0 + 0.9, source="bench"))
    rows.append(bench("fusion, 300 events (100 vision+100 OCR+100 speech)",
                      lambda: fuse(list(events)), 50))
    rows.append(bench("dispatch senses_doctor",
                      lambda: dispatch("senses_doctor"), 50))
    rows.append(bench("energy VAD, 3s 16kHz WAV (stdlib)",
                      lambda: EnergyVad().segments(
                          str(FIXTURES / "tone.wav")), 20))

    with tempfile.TemporaryDirectory() as tmp:
        db = os.path.join(tmp, "bench.db")
        journal = EventJournal(db)
        journal.record(events, session="bench")
        rows.append(bench("journal replay, 300-event session",
                          lambda: journal.replay("bench"), 20))
        counter = [0]

        def record():
            counter[0] += 1
            journal.record(events[:30], session=f"b{counter[0]}")
        rows.append(bench("journal record, 30 events", record, 20))
        journal.close()

    if importlib.util.find_spec("markitdown"):
        from siraj_senses.adapters.documents import MarkItDownReader
        reader = MarkItDownReader()
        for name in ("invoice.html", "invoice.docx", "invoice.pdf"):
            rows.append(bench(
                f"document read {name} (MarkItDown, local)",
                lambda n=name: reader.read(str(FIXTURES / n)), 10))
    else:
        print("<!-- [documents] extra not installed: document rows "
              "not measured, not guessed -->")

    print(f"Machine: {platform.machine()} / {platform.system()} "
          f"{platform.release()} / Python {platform.python_version()} / "
          f"{os.cpu_count()} CPUs")
    print()
    print("| Operation | Runs | Median ms | Min ms | Max ms |")
    print("|---|---:|---:|---:|---:|")
    for name, runs, med, lo, hi in rows:
        print(f"| {name} | {runs} | {med:.2f} | {lo:.2f} | {hi:.2f} |")


if __name__ == "__main__":
    main()
