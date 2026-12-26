# CPU latency benchmarks

Measured, never invented. Reproduce with:

```bash
pip install -e ".[documents]"   # for the document rows
python3 scripts/benchmark.py
```

## 2026-12-26 — shared cloud VM (honest context)

Machine: AMD EPYC 9D25 (4 vCPUs visible) / Linux 7.0.0 / Python 3.12.3.
Shared host, so max values include neighbour noise — medians are the
headline. Fixtures are the committed `tests/fixtures/` files
(invoice.html 221 B, invoice.docx 951 B, invoice.pdf 623 B,
tone.wav 3 s 16 kHz). Model-backed senses (YOLO, Whisper, PaddleOCR,
Piper) are **not** in this table: they were not installed on this
machine, and unmeasured numbers are not published.

| Operation | Runs | Median ms | Min ms | Max ms |
|---|---:|---:|---:|---:|
| fusion, 300 events (100 vision+100 OCR+100 speech) | 50 | 4.63 | 4.45 | 5.43 |
| dispatch senses_doctor | 50 | 0.33 | 0.32 | 0.37 |
| energy VAD, 3s 16kHz WAV (stdlib) | 20 | 2.48 | 2.43 | 2.86 |
| journal replay, 300-event session | 20 | 7.89 | 7.80 | 8.63 |
| journal record, 30 events | 20 | 0.67 | 0.59 | 1.11 |
| document read invoice.html (MarkItDown, local) | 10 | 6.49 | 6.11 | 70.02 |
| document read invoice.docx (MarkItDown, local) | 10 | 22.02 | 9.14 | 87.49 |
| document read invoice.pdf (MarkItDown, local) | 10 | 14.64 | 8.76 | 85.55 |

Takeaway: the fusion core, journal and VAD fallback are single-digit
milliseconds on CPU; local document conversion is tens of milliseconds
for small files. The heavy cost in any deployment is the optional
models, which stay lazy and unloaded until a sense is used.
