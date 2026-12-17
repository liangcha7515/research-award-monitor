import datetime as dt
import json
from pathlib import Path
import unittest
from monitor import CST, merged, parse, render, status

VERIFIED = json.loads((Path(__file__).resolve().parents[1] / 'verified.json').read_text(encoding='utf-8'))
SAMPLE = """<ul><li><a title="完整 &lt;标题&gt;" href="/p1/3381/2824/147575.html?foo=1">截断</a><span>2026-12-15</span></li>
<li><a href="/p1/3381/2824/147575.html#top">重复</a></li>
<li><a href="https://other.example/p1/3381/2824/99667.html">外站</a></li></ul>"""

class MonitorTests(unittest.TestCase):
    def test_parse(self):
        row = parse(SAMPLE)
        self.assertEqual(list(row), ['nsfc:147575'])
        self.assertEqual(row['nsfc:147575']['published'], '2026-12-15')
        self.assertEqual(row['nsfc:147575']['title'], '完整 <标题>')
    def test_failure(self):
        with self.assertRaises(ValueError):
            parse('<html>访问异常</html>')
    def test_status(self):
        now = dt.datetime(2026, 12, 16, tzinfo=CST)
        self.assertEqual(status(VERIFIED['nsfc:147575'], now), '未开始')
        self.assertEqual(status(VERIFIED['nsfc:99667'], now), '已截止')
        self.assertEqual(status(VERIFIED['nsfc:147575'], dt.datetime(2027, 2, 1, tzinfo=CST)), '申报中')
        self.assertEqual(status(VERIFIED['nsfc:147575'], dt.datetime(2027, 3, 22, 16, tzinfo=CST)), '已截止')
        self.assertEqual(status({}, now), '日期待核对')
    def test_merge_and_escape(self):
        today = dt.datetime(2026, 12, 16, tzinfo=CST)
        found = parse(SAMPLE)
        self.assertIn('完整 &lt;标题&gt;', render(found, today, None, True))
        combined = merged({'nsfc:99667': VERIFIED['nsfc:99667']}, found, VERIFIED)
        self.assertEqual(set(combined), {'nsfc:147575', 'nsfc:99667'})
        self.assertEqual(combined['nsfc:147575']['deadline'], '2027-03-22T16:00:00+08:00')
        self.assertNotIn('@@', render(combined, today, None, True))
