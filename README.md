# Siraj Senses 💡

**Eyes, ears, a mouth — and the fusion brain none of the parts have alone.**

Six great open-source projects give an AI agent senses. Each one alone is a
tool. Siraj Senses is the layer above them: one event model, cross-modal
grounding (which object is this text printed on? which speech segment is real
voice?), safety gates the upstreams lack, a localhost-only API, and an audit
trail for every upstream before it is trusted.

```mermaid
flowchart LR
  CAM[Camera / image] --> YOLO[YOLO detection]
  CAM --> OCR[PaddleOCR]
  MIC[Microphone / audio] --> VAD[Silero VAD - ONNX]
  MIC --> WH[Whisper]
  YOLO --> FUSION[Fusion brain<br/>grounding + timeline]
  OCR --> FUSION
  VAD --> FUSION
  WH --> FUSION
  FUSION --> AGENT[AI agent]
  AGENT --> PIPER[Piper TTS offline]
  AGENT --> COSY[CosyVoice - consent-gated]
```

## Why this is more than the sum
- **Cross-modal grounding:** OCR text linked to the detected object it sits
  on; speech segments confirmed against voice-activity windows; one timeline.
- **Safety the upstreams lack:** voice-cloning consent gate (CosyVoice has
  none), localhost-only serving (Piper upstream binds 0.0.0.0 unauthenticated),
  tar path-traversal guard, ONNX-only VAD (no TorchScript binary trust).
- **Audit-first:** every upstream source-scanned for malicious links,
  telemetry, exfiltration, miners and install hooks before listing —
  see [docs/AUDIT.md](docs/AUDIT.md).
- **Local-first, zero core dependencies:** the fusion core is pure stdlib;
  heavy models are lazy optional adapters.
- **Evolves daily:** a scheduled task noticeably develops, enhances and
  upgrades this repo every day — see [docs/DAILY-EVOLUTION.md](docs/DAILY-EVOLUTION.md)
  and [CHANGELOG.md](CHANGELOG.md).

## Quick start
```bash
git clone https://github.com/badrafinds/siraj-senses
cd siraj-senses
PYTHONPATH=src python -m siraj_senses.cli doctor   # audited adapters + install state
PYTHONPATH=src python -m siraj_senses.cli demo     # fusion brain, no models needed
PYTHONPATH=src python -m siraj_senses.cli tools    # MCP-shaped agent tool schemas
PYTHONPATH=src python -m siraj_senses.cli mcp      # MCP stdio server (JSON-RPC 2.0)
PYTHONPATH=src python -m siraj_senses.cli voices ~/piper-voices  # per-voice license verdicts
PYTHONPATH=src python -m siraj_senses.cli journal record examples/demo_events.json --session first
PYTHONPATH=src python -m siraj_senses.cli journal replay first   # re-fuse stored senses
python -m unittest discover -s tests -v
pip install -e ".[ears]"                            # add a sense when ready
```

## The six senses
| Sense | Project | License | Audit |
|---|---|---|---|
| Eyes | [YOLO / Ultralytics](https://github.com/ultralytics/ultralytics) | AGPL-3.0 | see docs/AUDIT.md |
| Eyes | [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | Apache-2.0 | see docs/AUDIT.md |
| Ears | [Whisper](https://github.com/openai/whisper) | MIT | SAFE |
| Ears | [Silero VAD](https://github.com/snakers4/silero-vad) | MIT | SAFE-WITH-CAUTION (ONNX path) |
| Mouth | [CosyVoice](https://github.com/QwenAudio/CosyVoice) | Apache-2.0 | SAFE-WITH-CAUTION (consent gate) |
| Mouth | [Piper](https://github.com/OHF-Voice/piper1-gpl) | GPL-3.0 engine, per-voice varies | SAFE-WITH-CAUTION (localhost only) |

Upstream licenses stay with their projects; this repo's own code is MIT.
Installing an adapter means accepting its license (note YOLO AGPL and
Piper GPL obligations before commercial redistribution).

## Status
v0.4.0 — fusion core, registry, safety gates, CLI, localhost API, SQLite
event journal + replay, MCP tool schema/dispatch (look/listen/speak/
voices/fuse/doctor/replay) served over a real MCP stdio server
(JSON-RPC 2.0: initialize, tools/list, tools/call, ping), Piper voice
manager that reads each voice's MODEL_CARD and refuses commercial
synthesis with non-commercial or unknown-license voices, OCR boxes
normalized into YOLO's coordinate space via a stdlib image-header
parser, 42 tests, CI.
Adapters are lazy and honest: a missing model raises an install hint, never
a fake result. Roadmap: [ROADMAP.md](ROADMAP.md).
