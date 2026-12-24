# Changelog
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
