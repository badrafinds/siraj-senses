# Roadmap
- [x] Complete YOLO + PaddleOCR audits (2026-12-24); eyes adapters end-to-end
      incl. OCR pixel->normalized boxes so grounding shares YOLO's space
- [ ] Real image/audio fixtures + adapter integration tests
- [ ] Streaming VAD -> Whisper live conversation loop
- [ ] Piper voice manager with per-voice license check
- [ ] CosyVoice inference wiring behind consent gate
- [x] Event journal (SQLite) + replay (2026-12-24, v0.2.0)
- [x] Agent tool schema (MCP) exposing look/listen/speak/fuse/doctor/replay (2026-12-24, v0.2.0)
- [ ] Benchmarks: latency per sense on CPU
- [ ] Piper voice manager: discover voices, parse MODEL_CARD, enforce license
- [ ] MCP stdio server wrapping tools.dispatch (JSON-RPC)
