# Changelog
## 2026-12-26 — v0.5.0 (document-reading sense)
- **MarkItDown integrated** (`adapters/documents.py`, tool
  `senses_read_document`, CLI `read FILE`): local PDF/Word/PowerPoint/
  Excel/HTML/CSV/EPUB/... -> Markdown for the fusion brain, returned
  with a TEXT SenseEvent. Audited first (docs/AUDIT.md):
  SAFE-WITH-CAUTION, every caution gated — URLs refused (no fetching/
  SSRF), Azure/LLM cloud never enabled and excluded from the new
  `[documents]` extra, audio refused (upstream sends it to Google's
  speech API), plugins + exiftool subprocess disabled, 25 MiB cap,
  missing package = install hint, never fake Markdown.
- Registry/doctor now lists seven audited upstreams. Tests 42 -> 50
  (gates, cloud-off factory proof, install-hint path; real conversion
  test runs where the [documents] extra is installed).
## 2026-12-26 — v0.4.0 (daily evolution #3)
- **MCP stdio server** (`mcp_server.py`, CLI `mcp`): JSON-RPC 2.0 over
  stdin/stdout wrapping `tools.dispatch` — `initialize` (protocol
  negotiation + serverInfo), `tools/list`, `tools/call` (text +
  structuredContent, tool errors as `isError` results carrying the
  dispatcher's honest hint), `ping`. Notifications get no reply;
  parse/invalid/method/params errors are JSON-RPC errors; garbage
  input is answered, never crashes the loop. Any MCP client can now
  use the senses without in-process imports.
- Tests 28 -> 42 (in-process handle() paths + stdio loop surviving
  garbage + subprocess smoke test through the real CLI).
  No new dependencies.
## 2026-12-25 — v0.3.0 (daily evolution #2)
- **Piper voice manager** (`voices.py`): discovers local voices
  (`.onnx` + `.onnx.json` config + `MODEL_CARD`, real Piper layout),
  parses language/sample-rate/speakers, and classifies each voice's own
  license — commercial allowed / excluded / unknown, with the deciding
  MODEL_CARD line kept as evidence. Non-commercial wording anywhere in
  the card wins over permissive mentions; unknown is never guessed.
- **License enforced, not claimed**: `PiperMouth.speak_to_wav(...,
  commercial=True)` and `senses_speak` now read the card and refuse
  non-commercial or unknown-license voices *before* Piper loads —
  `license_checked=true` alone no longer opens the gate. New
  `senses_voices` tool + CLI `voices DIR...` verdict table.
- Tests 20 -> 28 (real on-disk voice fixtures, gate-order proof).
  No new dependencies.
## 2026-12-24 — v0.2.0 (daily evolution #1)
- **Event journal + replay** (`journal.py`): SQLite store for every
  SenseEvent, sessions, modality/time queries, JSONL export, and replay
  that re-fuses a stored session through the brain — senses now remember.
  `Senses(journal=...)` records look/listen automatically; CLI
  `journal record|sessions|replay`.
- **Agent tool schema (MCP-shaped)** (`tools.py`): senses_look / listen /
  speak / fuse / doctor / replay with JSON-Schema inputs + in-process
  dispatcher; CLI `tools` and `tool NAME '{...}'`. Missing model returns
  an install hint, never a fake result; speak is gated on
  `license_checked=true` (Piper per-voice MODEL_CARD).
- **Eyes grounding fixed end-to-end**: PaddleOCR pixel boxes are normalized
  into YOLO's 0..1 space using a new stdlib image-header parser
  (`imaging.py`: PNG/JPEG/GIF/BMP/WebP, no Pillow). Fusion refuses to
  ground un-normalized pixel boxes instead of linking them wrong.
- CLI `serve` wired to the localhost-only API. Tests 6 -> 20 (real PNG
  fixture, journal persistence/replay, tool gates). No new dependencies.
## 2026-12-24 — v0.1.0
- Born: fusion brain, audited adapter registry (4/6 audits complete),
  safety gates (voice consent, localhost-only, traversal guard), CLI
  doctor/fuse/demo, localhost API, tests, CI, daily-evolution schedule.
