"""Synthetic messy-HTML extraction, dedupe, quality metrics. Stdlib only."""
import hashlib, re
from html.parser import HTMLParser

class _Text(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self,t,a):
        if t in ("script","style","nav","footer"): self.skip+=1
    def handle_endtag(self,t):
        if t in ("script","style","nav","footer") and self.skip: self.skip-=1
    def handle_data(self,d):
        if not self.skip and d.strip(): self.parts.append(d.strip())

def extract_text(html):
    p=_Text(); p.feed(html or "")
    return re.sub(r"\s+"," "," ".join(p.parts)).strip()

def fingerprint(text):
    norm=re.sub(r"[^a-z0-9 ]","",text.lower())
    return hashlib.sha256(re.sub(r"\s+"," ",norm).encode()).hexdigest()

def dedupe(docs):
    seen={}; kept=[]
    for d in docs:
        fp=fingerprint(d["text"])
        if fp not in seen:
            seen[fp]=d["id"]; kept.append(d)
    return kept

def quality_metrics(docs):
    if not docs: return {"count":0,"empty_rate":0,"avg_chars":0,"duplicate_rate":0}
    texts=[d["text"] for d in docs]
    fps=[fingerprint(t) for t in texts]
    return {"count":len(docs),
      "empty_rate":round(sum(1 for t in texts if not t.strip())/len(texts),3),
      "avg_chars":round(sum(len(t) for t in texts)/len(texts),1),
      "duplicate_rate":round(1-len(set(fps))/len(fps),3),
      "boilerplate_rate":round(sum(1 for t in texts if "cookie" in t.lower())/len(texts),3)}
