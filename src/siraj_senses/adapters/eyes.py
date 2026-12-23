from . import load
from ..events import SenseEvent, Modality
class YoloEyes:
    def __init__(self, model="yolo11n.pt"): self.model_name=model; self._m=None
    def detect(self, image_path):
        if self._m is None:
            ultra=load("ultralytics","pip install ultralytics")
            ultra.settings.update({"sync": False})  # audit: kill GA telemetry
            self._m=ultra.YOLO(self.model_name)
        out=[]
        for r in self._m(image_path, verbose=False):
            h,w=r.orig_shape
            for b in r.boxes:
                x1,y1,x2,y2=[float(v) for v in b.xyxy[0]]
                out.append(SenseEvent(Modality.VISION, r.names[int(b.cls)], float(b.conf),
                                      bbox=(x1/w,y1/h,x2/w,y2/h), source="yolo"))
        return out
class PaddleOcrEyes:
    def __init__(self, lang="en"): self.lang=lang; self._m=None
    def read(self, image_path):
        if self._m is None:
            self._m=load("paddleocr","pip install paddleocr").PaddleOCR(lang=self.lang, use_angle_cls=True)
        result=self._m.ocr(image_path, cls=True)[0] or []
        out=[]
        for box,(text,conf) in result:
            xs=[p[0] for p in box]; ys=[p[1] for p in box]
            out.append(SenseEvent(Modality.OCR,"text",float(conf),text=text,
                                  bbox=(min(xs),min(ys),max(xs),max(ys)),source="paddleocr",
                                  meta={"bbox_units":"pixels"}))
        return out
