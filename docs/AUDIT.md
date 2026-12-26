# Upstream source audit — 2026-12-23/24, MarkItDown 2026-12-26

Method: shallow clone, read-only text inspection, nothing installed or run.
Scanned: install hooks, network/telemetry endpoints, download domains,
eval/exec/subprocess, obfuscation, credential/env exfiltration, miners,
suspicious binaries.

- **openai/whisper — SAFE.** Official, MIT. Only download: checksum-pinned
  model weights from OpenAI Azure CDN. No telemetry. ffmpeg subprocess with
  argv list (no shell).
- **snakers4/silero-vad — SAFE-WITH-CAUTION.** Clean source, zero network in
  package. Bundled TorchScript .jit is opaque executable-capable binary:
  we use the ONNX path only. One caller-URL download helper without
  checksum: never call with untrusted URLs.
- **QwenAudio/CosyVoice — SAFE-WITH-CAUTION.** Official transferred repo,
  Apache-2.0, no telemetry/exfiltration/miner. Cautions: README suggests
  Alibaba mirror + --trusted-host (we refuse; normal PyPI only), extra
  package indexes, optional servers bind 0.0.0.0, trust_remote_code in
  optional paths, no voice-clone consent check (our gate enforces it).
- **OHF-Voice/piper1-gpl — SAFE-WITH-CAUTION.** Official successor, GPL-3.0
  engine, per-voice licenses vary (lessac-derived voices exclude commercial
  synthesis). No telemetry/exfiltration. Cautions: HTTP server 0.0.0.0:5000
  unauthenticated (we force localhost), voice downloads unchecksummed,
  tar extractall traversal risk in g2pW path (our guard), training
  torch.load weights_only=False (trusted checkpoints only).
- **ultralytics/ultralytics — SAFE-WITH-CAUTION.** Official, AGPL-3.0
  (commercial = paid Enterprise license). No install hooks/binaries/miners.
  Downloads from ultralytics GitHub releases/assets only. CAUTION: anonymous
  Google Analytics telemetry ON by default (utils/events.py) — our adapter
  forces sync=False. Pin exact version: Dec 2024 hijacked PyPI releases
  shipped a crypto miner (compromised release, not this source tree).
- **PaddlePaddle/PaddleOCR — SAFE-WITH-CAUTION.** Official Baidu org,
  Apache-2.0, bare setup shim, no miners/binaries. Model weights from Baidu
  BOS (paddleocr.bj.bcebos.com); optional cloud API paddleocr.aistudio-app.com
  only in hosted mode — we run local models only, never cloud for private
  documents. Env reads are its own config vars only.

- **microsoft/markitdown — SAFE-WITH-CAUTION (2026-12-26).** Official
  Microsoft, MIT. Hatchling build, no setup.py/install hooks, no
  telemetry in core, no miners/obfuscation/credential exfiltration.
  Core deps: beautifulsoup4, requests, certifi, markdownify, magika,
  charset-normalizer, defusedxml. Cautions, each gated in our adapter:
  (1) convert() fetches http/https/file/data URIs — we refuse URLs and
  call convert_local() only; (2) Azure Document Intelligence / Content
  Understanding converters register only when an endpoint kwarg is
  passed — we never pass one and the [documents] extra excludes the
  azure packages; (3) LLM image captioning only with a caller-supplied
  llm_client — never supplied; (4) audio transcription sends audio to
  Google's speech API — audio/video/image extensions refused outright;
  (5) YouTube/Wikipedia/Bing converters key off URLs — unreachable
  local-only, youtube extra excluded; (6) exiftool subprocess (argv
  list, version-checked) — disabled via exiftool_path=""; (7) entry-
  point plugins off by default upstream — we pass enable_plugins=False
  explicitly. Archive/PDF resource limits exist upstream; we add a
  25 MiB input cap and output cap on top.

All seven audits complete 2026-12-24. No malicious links or intentions in any
source tree. Cautions are telemetry, licensing, provenance and deployment —
each neutralized by a gate in this repo.
