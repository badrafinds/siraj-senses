"""Audited adapter registry. Every upstream was source-scanned before listing."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Adapter:
    name:str; sense:str; repo:str; license:str; audit:str; install:str; caution:str
ADAPTERS=[
 Adapter("yolo","eyes","https://github.com/ultralytics/ultralytics","AGPL-3.0 (upstream)","SAFE-WITH-CAUTION 2026-12-24","pip install ultralytics","Google Analytics telemetry ON by default upstream: adapter forces sync=False. AGPL obligations; pin exact version (Dec 2024 PyPI hijack shipped miner in compromised release, not source)."),
 Adapter("paddleocr","eyes","https://github.com/PaddlePaddle/PaddleOCR","Apache-2.0","SAFE-WITH-CAUTION 2026-12-24","pip install paddleocr","Models from Baidu BOS storage; local inference only, never AI Studio/Qianfan cloud for private docs. Pin versions."),
 Adapter("whisper","ears","https://github.com/openai/whisper","MIT","SAFE 2026-12-23","pip install openai-whisper","Model weights checksum-pinned from OpenAI CDN."),
 Adapter("silero-vad","ears","https://github.com/snakers4/silero-vad","MIT","SAFE-WITH-CAUTION 2026-12-23","pip install silero-vad","Use ONNX path, not TorchScript .jit."),
 Adapter("cosyvoice","mouth","https://github.com/QwenAudio/CosyVoice","Apache-2.0","SAFE-WITH-CAUTION 2026-12-23","clone + requirements (normal PyPI only)","No built-in voice-clone consent check: our gate enforces it. Never use --trusted-host mirrors."),
 Adapter("piper","mouth","https://github.com/OHF-Voice/piper1-gpl","GPL-3.0-or-later (engine); per-voice licenses vary","SAFE-WITH-CAUTION 2026-12-23","pip install piper-tts","HTTP server binds 0.0.0.0 unauthenticated upstream: we force localhost. Check each voice MODEL_CARD before commercial use."),
 Adapter("markitdown","read","https://github.com/microsoft/markitdown","MIT","SAFE-WITH-CAUTION 2026-12-26","pip install 'markitdown[pdf,docx,pptx,xlsx]'","Local files only: URLs refused, Azure/LLM cloud never enabled (extras excluded), audio refused (upstream sends it to Google speech API), plugins + exiftool subprocess disabled, size-capped."),
]
def by_sense(sense): return [a for a in ADAPTERS if a.sense==sense]
