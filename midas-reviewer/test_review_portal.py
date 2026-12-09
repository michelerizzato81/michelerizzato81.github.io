"""Offline structural checks for the reviewer portal and historical links."""
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import unittest
from urllib.parse import urlparse
import build_review_portal as build

ROOT=Path(__file__).resolve().parent

class Page(HTMLParser):
    def __init__(self,text):
        super().__init__()
        self.ids=[];self.href=[];self.summaries=0;self.details=0;self.primary=[]
        self.scripts=0;self.forms=0
        self.feed(text)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if "id" in a:self.ids.append(a["id"])
        if tag=="a" and "href" in a:
            self.href.append(a["href"])
            if a.get("class")=="primary":self.primary.append(a["href"])
        if tag=="details":self.details+=1
        if tag=="summary":self.summaries+=1
        if tag=="script":self.scripts+=1
        if tag=="form":self.forms+=1

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=json.loads((ROOT/"reviewer-manifest.json").read_text())
        cls.page_text=(ROOT/"index.html").read_text()
        cls.page=Page(cls.page_text)
        cls.archive=Page((ROOT/"evidence-20261209.html").read_text())
    def test_build_reproducible(self):
        self.assertEqual(self.page_text,build.render())
    def test_five_distinct_projects_and_primary_actions(self):
        ps=self.manifest["projects"]
        self.assertEqual(len(ps),5)
        self.assertEqual(len({p["repo"] for p in ps}),5)
        self.assertEqual(len({p["id"] for p in ps}),5)
        self.assertEqual(self.page.primary,[p["demo"] for p in ps])
        self.assertEqual(self.page.details,5)
        self.assertEqual(self.page.summaries,5)
    def test_anchor_integrity(self):
        for page in [self.page,self.archive]:
            self.assertEqual(len(page.ids),len(set(page.ids)))
            for h in page.href:
                if h.startswith("#"):self.assertIn(h[1:],page.ids)
                elif h.startswith("evidence-20261209.html#"):
                    self.assertIn(h.split("#",1)[1],self.archive.ids)
    def test_external_links_are_expected(self):
        for h in self.page.href:
            if "://" in h:
                p=urlparse(h)
                self.assertEqual(p.scheme,"https")
                self.assertIn(p.hostname,{"github.com","x.com","michelerizzato81.github.io"})
                self.assertFalse(p.username)
                self.assertFalse(p.password)
        for p in self.manifest["projects"]:
            root="https://github.com/michelerizzato81/"+p["repo"]
            self.assertRegex(p["commit"],r"^[0-9a-f]{40}$")
            for h in (p["video"],p["recorded_url"],root+"/tree/"+p["commit"],root+"/blob/"+p["commit"]+"/"+p["report"]):
                self.assertIn(h,self.page.href)
    def test_no_script_form_or_external_resource(self):
        self.assertEqual(self.page.scripts,0)
        self.assertEqual(self.page.forms,0)
        self.assertIn("connect-src 'none'",self.page_text)
        self.assertNotRegex(self.page_text,r'<(?:img|script|iframe|link)\b[^>]+(?:src|href)=')
    def test_old_links_preserved_when_baseline_available(self):
        # The baseline may be absent from a shallow public clone.
        ref=self.manifest["archive_commit"]
        result=subprocess.run(["git","show",ref+":midas-reviewer/index.html"],cwd=ROOT,capture_output=True,text=True)
        if result.returncode:self.skipTest("Baseline git object absent; use full repository history")
        old=Page(result.stdout)
        self.assertFalse(Counter(old.href)-Counter(self.archive.href))
    def test_clear_evidence_boundaries(self):
        self.assertIn("No physical Seeker test",self.page_text)
        self.assertIn("No payment certification",self.page_text)
        self.assertIn("not newly against the provider",self.page_text)
        self.assertIn("Recorded authorized provider tests are separate",self.page_text)

if __name__=="__main__":unittest.main()
