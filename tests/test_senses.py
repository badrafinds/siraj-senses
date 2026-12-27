import sys, pathlib, unittest
sys.path.insert(0,str(pathlib.Path(__file__).parents[1]/"src"))
from siraj_senses.events import SenseEvent, Modality
from siraj_senses.fusion import fuse
from siraj_senses.safety import require_voice_consent, require_localhost, safe_member_path, ConsentError
from siraj_senses.registry import ADAPTERS
class T(unittest.TestCase):
    def test_grounding(self):
        r=fuse([SenseEvent(Modality.VISION,"invoice",.9,bbox=(0,0,1,1)),
                SenseEvent(Modality.OCR,"text",.9,text="Total",bbox=(.1,.1,.5,.2))])
        self.assertEqual(r["grounding_links"][0]["on_object"],"invoice")
        self.assertEqual(r["summary"]["read_text"],"Total")
    def test_contained_tie_grounds_to_smallest_box(self):
        # Regression (Ali Renan): table and bottle both contain the
        # label OCR at score 1.0; first-box-wins grounded to table.
        table=SenseEvent(Modality.VISION,"table",.95,bbox=(0,0,1,1))
        bottle=SenseEvent(Modality.VISION,"bottle",.9,bbox=(.4,.3,.6,.7))
        label=SenseEvent(Modality.OCR,"text",.9,text="Cola",bbox=(.45,.45,.55,.55))
        for objects in ([table,bottle],[bottle,table]):
            r=fuse(objects+[label])
            self.assertEqual(r["grounding_links"][0]["on_object"],"bottle")
            self.assertEqual(r["grounding_links"][0]["score"],1.0)
    def test_contained_equal_area_tie_is_deterministic(self):
        label=SenseEvent(Modality.OCR,"text",.9,text="Cola",bbox=(.45,.45,.55,.55))
        a=SenseEvent(Modality.VISION,"alpha",.9,bbox=(.4,.3,.6,.7))
        b=SenseEvent(Modality.VISION,"beta",.9,bbox=(.4,.3,.6,.7))
        for objects in ([a,b],[b,a]):
            r=fuse(objects+[label])
            self.assertEqual(r["grounding_links"][0]["on_object"],"alpha")
    def test_low_confidence_dropped(self):
        r=fuse([SenseEvent(Modality.VISION,"ghost",.1,bbox=(0,0,1,1))])
        self.assertEqual(r["summary"]["objects"],0)
    def test_consent_gate(self):
        with self.assertRaises(ConsentError): require_voice_consent("x",None)
        self.assertTrue(require_voice_consent("x","signed 2026-12-24"))
    def test_localhost_only(self):
        with self.assertRaises(ValueError): require_localhost("0.0.0.0")
    def test_traversal_blocked(self):
        with self.assertRaises(ValueError): safe_member_path("/tmp/base","../etc/passwd")
    def test_registry_complete(self):
        self.assertEqual({a.sense for a in ADAPTERS},{"eyes","ears","mouth","read"})
        self.assertEqual(len(ADAPTERS),7)
if __name__=="__main__": unittest.main()
