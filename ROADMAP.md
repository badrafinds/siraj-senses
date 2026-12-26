# Roadmap
- [x] Complete YOLO + PaddleOCR audits (2026-12-24); eyes adapters end-to-end
      incl. OCR pixel->normalized boxes so grounding shares YOLO's space
- [ ] Real image/audio fixtures + adapter integration tests
- [ ] Streaming VAD -> Whisper live conversation loop
- [ ] CosyVoice inference wiring behind consent gate
- [x] Event journal (SQLite) + replay (2026-12-24, v0.2.0)
- [x] Agent tool schema (MCP) exposing look/listen/speak/fuse/doctor/replay (2026-12-24, v0.2.0)
- [ ] Benchmarks: latency per sense on CPU
- [x] Piper voice manager: discover voices, parse MODEL_CARD, enforce
      license (2026-12-25, v0.3.0)
- [x] MCP stdio server wrapping tools.dispatch (JSON-RPC)
      (2026-12-26, v0.4.0)
- [x] Document-reading sense: MarkItDown local-only adapter, audited
      + gated (2026-12-26, v0.5.0)
- [ ] Document events into journal/fusion sessions (read -> fuse -> replay)
