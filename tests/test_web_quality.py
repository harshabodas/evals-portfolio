import sys; sys.path.insert(0,"src/evals"); sys.path.insert(0,"src")
import sys, unittest
sys.path.insert(0,"src")
from web_quality.extract import extract_text, dedupe, quality_metrics
class T(unittest.TestCase):
    def test_extract_strips_script_nav(self):
        h="<html><nav>Menu</nav><script>x()</script><body><h1>Title</h1><p>Hello   world</p></body></html>"
        self.assertEqual(extract_text(h),"Title Hello world")
    def test_dedupe_and_metrics(self):
        docs=[{"id":1,"text":"Hello world"},{"id":2,"text":"hello, world!"},{"id":3,"text":""}]
        self.assertEqual(len(dedupe(docs)),2)
        m=quality_metrics(docs); self.assertEqual(m["count"],3); self.assertGreater(m["duplicate_rate"],0)
if __name__=="__main__": unittest.main()
