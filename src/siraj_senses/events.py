from dataclasses import dataclass, field, asdict
from enum import Enum
import time, uuid
class Modality(str, Enum):
    VISION="vision"; OCR="ocr"; SPEECH="speech"; VOICE_ACTIVITY="voice_activity"; SPEECH_OUT="speech_out"; TEXT="text"
@dataclass
class SenseEvent:
    modality: Modality
    label: str
    confidence: float=1.0
    text: str=""
    bbox: tuple|None=None          # x1,y1,x2,y2 normalized 0..1
    start: float|None=None         # seconds, audio timeline
    end: float|None=None
    source: str="manual"
    meta: dict=field(default_factory=dict)
    ts: float=field(default_factory=time.time)
    id: str=field(default_factory=lambda: uuid.uuid4().hex[:12])
    def __post_init__(self):
        if not 0.0<=self.confidence<=1.0: raise ValueError("confidence must be 0..1")
        if self.bbox is not None and len(self.bbox)!=4: raise ValueError("bbox needs 4 values")
    def to_dict(self):
        d=asdict(self); d["modality"]=self.modality.value; return d
    @classmethod
    def from_dict(cls,d):
        d=dict(d); d["modality"]=Modality(d["modality"])
        if d.get("bbox"): d["bbox"]=tuple(d["bbox"])
        return cls(**{k:v for k,v in d.items() if k in cls.__dataclass_fields__})
