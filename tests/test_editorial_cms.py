import datetime as dt
import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import editorial_cms as cms

class EditorialCMS(unittest.TestCase):
    def draft(self,**changes):
        a=dict(slug="test-cms-fixture",title="Test <script>alert(1)</script>",description="Descrizione",
               category="Media",author="Redazione",date="2026-12-11",
               body="## Titolo\n\n**Test** <img src=x onerror=alert(1)>\n\n[Fonte](https://example.org)\n\n[No](javascript:alert(1))")
        return dict(a,**changes)
    def test_plan(self):
        before=(ROOT/"index.html").read_text(encoding="utf-8")
        result=cms.plan(self.draft(),ROOT,dt.date(2026,12,11))
        self.assertEqual(len(result),4)
        new=result["index.html"]
        self.assertIn("test-cms-fixture.html",new)
        for a in json.loads((ROOT/cms.CATALOG).read_text(encoding="utf-8")):
            self.assertIn(a["slug"]+".html",new)
        self.assertEqual(before.split('<section class="newsletter"')[1],new.split('<section class="newsletter"')[1])
        page=result["articoli/test-cms-fixture.html"]
        self.assertNotIn("<script>alert(1)</script>",page)
        self.assertNotIn("<img src=x",page)
        self.assertNotIn('href="javascript:',page)
        self.assertIn('href="https://example.org"',page)
        self.assertIn("test-cms-fixture.html",result["sitemap.xml"])
        self.assertFalse((ROOT/"articoli/test-cms-fixture.html").exists())
    def test_invalid_slug(self):
        with self.assertRaises(ValueError): cms.plan(self.draft(slug="../escape"),ROOT)
    def test_duplicate(self):
        with self.assertRaises(ValueError): cms.plan(self.draft(slug="uno-sponsor-non-compra-solo-un-logo"),ROOT,dt.date(2026,12,11))
    def test_future(self):
        with self.assertRaises(ValueError): cms.plan(self.draft(date="2027-01-01"),ROOT,dt.date(2026,12,11))
    def test_cover(self):
        with self.assertRaises(ValueError): cms.validate(self.draft(cover="https://example.org/photo.jpg"))
        with self.assertRaises(ValueError): cms.validate(self.draft(cover="assets/test.jpg"))
    def test_missing(self):
        with self.assertRaises(ValueError): cms.validate(self.draft(title=""))
if __name__=="__main__":unittest.main()
