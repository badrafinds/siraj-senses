# Roadmap
- [x] Complete YOLO + PaddleOCR audits (2026-12-24); eyes adapters end-to-end
      incl. OCR pixel->normalized boxes so grounding shares YOLO's space
- [x] Real fixtures + adapter integration tests (2026-12-26, v0.6.0:
      committed HTML/DOCX/PDF/WAV fixtures, real conversion in CI;
      image fixture 2026-12-27 v0.8.0; YOLO/PaddleOCR model
      integration test still open)
- [x] Streaming VAD -> Whisper live conversation loop (2026-12-26,
      v0.7.0: chunk-fed StreamingVad + per-utterance Whisper,
      senses_stream_listen tool + stream CLI; live microphone input
      still open below)
- [ ] Live microphone input (audited capture lib) feeding listen_stream
- [ ] CosyVoice inference wiring behind consent gate
- [x] Event journal (SQLite) + replay (2026-12-24, v0.2.0)
- [x] Agent tool schema (MCP) exposing look/listen/speak/fuse/doctor/replay (2026-12-24, v0.2.0)
- [x] Benchmarks: latency per sense on CPU (2026-12-26, v0.6.0,
      docs/BENCHMARKS.md; model-backed senses when installed)
- [x] Piper voice manager: discover voices, parse MODEL_CARD, enforce
      license (2026-12-25, v0.3.0)
- [x] MCP stdio server wrapping tools.dispatch (JSON-RPC)
      (2026-12-26, v0.4.0)
- [x] Document-reading sense: MarkItDown local-only adapter, audited
      + gated (2026-12-26, v0.5.0)
- [x] Document events into journal/fusion sessions (read -> fuse ->
      replay) (2026-12-26, v0.6.0)
- [x] Unified share gate: share-check sniffs magic, routes to
      every container census, one verdict, lying extension
      escalates, unknown never clean (2026-12-30, v0.12.0)
- [x] RPM package mirror (2027-01-02, v0.14.0: build
      host/packager/cookie/changelog census, scriptlet
      home paths/fetches, header-vs-cpio-vs-FILEDIGESTS
      divergence, rebuild strip with recomputed hashes,
      signed/zstd refused; share-check routes by magic)
- [x] MCP Registry listing via OCI/GHCR image
      (`io.github.badrafinds/siraj-senses` v0.13.0, published
      2027-01-02, verified Active in the registry; package
      labelled Public)
- [ ] PyPI publish (pip install siraj-senses)
- [x] Zero-model eyes: stdlib image facts (EXIF display size,
      animation, progressive) + per-sense look() degradation
      (2026-12-27, v0.8.0)
- [x] Container mirrors: image/audio/FLAC-Ogg/video/ZIP/TAR/
      wrapper/SQLite/font/7z/RAR/ISO share-gate census + strip
      (2026-12-27/28); ELF builder-identity mirror (2026-12-28,
      v0.10.0: DWARF home paths, .comment, build-id/debuglink
      join key, RPATH, Go buildinfo, overlay, ET_CORE refused);
      PE/Windows executable mirror (2026-12-28, example 51:
      PDB path class/GUID, Rich header, certificate table,
      overlay, signed refused) and Mach-O mirror (2026-12-28,
      example 52: LC_UUID dSYM join, rpath classes, signature
      team/entitlements, fat-slice divergence, signed/core
      refused) -- executable trio complete;
      Debian package mirror (2026-12-29, v0.11.0: ar stamps,
      control maintainer identity, script home paths/fetches,
      data-tar owners, changelog authors, three-inventory
      md5sums/conffiles/data divergence census, rebuild strip
      realigning md5sums, signed/zstd refused)
