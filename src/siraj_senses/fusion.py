"""The fusion brain: cross-modal grounding no single upstream provides.
Links OCR text to the detected object it sits on, speech segments to voice
activity, and produces one timeline an agent can reason over."""
from .events import SenseEvent, Modality
def _iou(a,b):
    x1,y1=max(a[0],b[0]),max(a[1],b[1]); x2,y2=min(a[2],b[2]),min(a[3],b[3])
    inter=max(0,x2-x1)*max(0,y2-y1)
    area=lambda r:(r[2]-r[0])*(r[3]-r[1])
    union=area(a)+area(b)-inter
    return inter/union if union else 0.0
def _contains(outer,inner):
    return outer[0]<=inner[0] and outer[1]<=inner[1] and outer[2]>=inner[2] and outer[3]>=inner[3]
def fuse(events:list[SenseEvent], min_confidence:float=0.25)->dict:
    ev=[e for e in events if e.confidence>=min_confidence]
    _norm=lambda e: e.bbox and all(0.0<=v<=1.0 for v in e.bbox)
    objects=[e for e in ev if e.modality==Modality.VISION and _norm(e)]
    texts=[e for e in ev if e.modality==Modality.OCR and e.bbox]
    groundable=[t for t in texts if _norm(t)]  # pixel boxes never ground wrong
    links=[]
    for t in groundable:
        best=None
        for o in objects:
            score=1.0 if _contains(o.bbox,t.bbox) else _iou(o.bbox,t.bbox)
            if best is None or score>best[1]: best=(o,score)
        if best and best[1]>0:
            links.append({"text_event":t.id,"text":t.text,"on_object":best[0].label,"object_event":best[0].id,"score":round(best[1],3)})
    speech=[e for e in ev if e.modality==Modality.SPEECH]
    vad=[e for e in ev if e.modality==Modality.VOICE_ACTIVITY]
    for s in speech:
        s.meta["vad_confirmed"]=any(v.start is not None and s.start is not None and v.start<=s.start and (v.end or 0)>=(s.end or 0) for v in vad) if vad else None
    documents=[e for e in ev if e.modality==Modality.TEXT]
    # Cross-modal: OCR/speech text that literally appears in a read
    # document is grounded in that document (exact normalized match,
    # never fuzzy-invented).
    _norm_text=lambda s:" ".join(str(s).lower().split()).strip(" .")
    doc_links=[]
    for e in texts+speech:
        needle=_norm_text(e.text)
        if len(needle)<4: continue
        for d in documents:
            if needle in _norm_text(d.text):
                doc_links.append({"event":e.id,"modality":e.modality.value,
                                  "text":e.text,"document_event":d.id,
                                  "document":d.meta.get("path") or d.label})
    timeline=sorted(ev,key=lambda e:(e.start if e.start is not None else 0,e.ts))
    return {"events":[e.to_dict() for e in timeline],"grounding_links":links,
            "document_links":doc_links,
            "summary":{"objects":len(objects),"texts":len(texts),"speech_segments":len(speech),
                       "documents":len(documents),
                       "transcript":" ".join(s.text for s in speech if s.text),
                       "read_text":" ".join(t.text for t in texts if t.text),
                       "document_text":"\n\n".join(d.text for d in documents if d.text)}}
