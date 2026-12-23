import argparse, json, sys
from .registry import ADAPTERS
from .events import SenseEvent
from .fusion import fuse
def main(argv=None):
    p=argparse.ArgumentParser(prog="siraj-senses",description="Eyes, ears, mouth, fusion brain for AI agents.")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("doctor",help="show audited adapters + install state")
    f=sub.add_parser("fuse",help="fuse a JSON list of sense events"); f.add_argument("file")
    sub.add_parser("demo",help="run the fusion brain on built-in sample events")
    a=p.parse_args(argv)
    if a.cmd=="doctor":
        import importlib.util
        mods={"yolo":"ultralytics","paddleocr":"paddleocr","whisper":"whisper","silero-vad":"silero_vad","piper":"piper","cosyvoice":"cosyvoice"}
        for ad in ADAPTERS:
            installed=importlib.util.find_spec(mods[ad.name]) is not None
            print(f"{ad.sense:5} {ad.name:10} audit={ad.audit:28} installed={installed}  {ad.install}")
        return 0
    if a.cmd=="fuse":
        events=[SenseEvent.from_dict(d) for d in json.load(open(a.file))]
        print(json.dumps(fuse(events),indent=2)); return 0
    if a.cmd=="demo":
        from .events import Modality
        events=[SenseEvent(Modality.VISION,"invoice",0.94,bbox=(0.1,0.1,0.9,0.9),source="demo"),
                SenseEvent(Modality.OCR,"text",0.98,text="Total 4,900 DZD",bbox=(0.2,0.7,0.6,0.8),source="demo"),
                SenseEvent(Modality.VOICE_ACTIVITY,"voice",1.0,start=0.0,end=2.5,source="demo"),
                SenseEvent(Modality.SPEECH,"speech",1.0,text="Read the total please",start=0.1,end=2.4,source="demo")]
        print(json.dumps(fuse(events),indent=2)); return 0
if __name__=="__main__": sys.exit(main())
