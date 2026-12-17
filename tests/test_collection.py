import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import monitor

LISTING = """<ul>
<li><a href="147575.html#top" title="中波合作">中波…</a><span>2026-12-15</span></li>
<li><a href="/p1/3381/2824/147575.html">重复链接</a></li>
<li><a href="145508.html" title="数学&lt;br&gt;专项">数学...</a><span>2026-11-10</span></li>
</ul>"""


class CollectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name) / 'out'
        self.archive = Path(temp.name) / 'archive' / 'notices.json'
        quiet = patch('monitor.report')
        self.report = quiet.start()
        self.addCleanup(quiet.stop)

    def collect(self, listing):
        with patch('monitor.fetch', return_value=listing):
            monitor.run(self.output, self.archive)
        return json.loads(self.archive.read_text(encoding='utf-8'))['items']

    def test_repeat_and_rollover(self):
        first = self.collect(LISTING)
        self.assertEqual(len(first), 2)
        self.assertEqual(first['nsfc:145508']['title'], '数学专项')
        self.assertIn('deadline', first['nsfc:147575'])
        with patch('monitor.write_json', wraps=monitor.write_json) as write:
            self.assertEqual(first, self.collect(LISTING))
            self.assertEqual(write.call_count, 1)  # refresh artifact, leave archive alone
        self.assertIn('新增 0 条', self.report.call_args.args[0])
        next_items = self.collect('<li><a href="144767.html">新项目</a></li>')
        self.assertEqual(len(next_items), 3)
        self.assertEqual(next_items['nsfc:147575'], first['nsfc:147575'])
        self.assertIsNone(next_items['nsfc:144767'].get('deadline'))

    def test_no_date_and_unsafe_links(self):
        rows = monitor.parse('<a href="123.html">正常</a><span>2026-02-30</span>'
                             '<a href="//evil.invalid/p1/3381/2824/34.html">外站</a>'
                             '<a href="javascript:void(0)">伪链接</a>')
        self.assertEqual(list(rows), ['nsfc:123'])
        self.assertIsNone(rows['nsfc:123']['published'])
        rows['nsfc:123']['url'] = '123.html'
        with self.assertRaises(ValueError):
            monitor.render(rows, monitor.dt.datetime.now(monitor.CST), None, True)

    def test_failed_fetch_preserves_previous_files(self):
        self.collect(LISTING)
        old = self.archive.read_bytes()
        shown = (self.output / 'index.html').read_bytes()
        with self.assertRaises(ValueError):
            self.collect('<title>Service unavailable</title>')
        with patch('monitor.fetch', side_effect=TimeoutError()), self.assertRaises(TimeoutError):
            monitor.run(self.output, self.archive)
        self.assertEqual(self.archive.read_bytes(), old)
        self.assertEqual((self.output / 'index.html').read_bytes(), shown)

    def test_offline_never_enters_archive(self):
        with patch('monitor.fetch') as fetch:
            monitor.run(self.output, self.archive, offline=True)
            fetch.assert_not_called()
        self.assertFalse(self.archive.exists())
        preview = self.output / 'notices.json'
        self.assertTrue(json.loads(preview.read_text(encoding='utf-8'))['sample'])
        with self.assertRaises(ValueError):
            monitor.run(self.output, preview, offline=True)
        with self.assertRaises(ValueError):
            monitor.run(self.output / 'next', preview)

    def test_review_can_be_withdrawn(self):
        old = self.collect(LISTING)
        new = monitor.merged(old, {}, {})
        self.assertNotIn('deadline', new['nsfc:147575'])

    def test_retry_temporary_errors_only(self):
        unavailable = HTTPError(monitor.SOURCE, 503, 'unavailable', {}, None)
        denied = HTTPError(monitor.SOURCE, 403, 'denied', {}, None)
        self.addCleanup(unavailable.close)
        self.addCleanup(denied.close)
        with patch('sys.stderr'), patch('monitor.time.sleep') as pause, patch('monitor.read_page',
                side_effect=[unavailable, TimeoutError(), LISTING, denied]) as request:
            self.assertEqual(monitor.fetch(), LISTING)
            self.assertEqual(pause.call_count, 2)
            with self.assertRaises(HTTPError):
                monitor.fetch()
            self.assertEqual(request.call_count, 4)

    def test_complete_title_checks_prefix(self):
        short = '关于发布科研项目...'
        page = ('<title>关于发布科研项目<br>申报指南 - 国家自然科学基金委员会</title>'
                '<meta name="ArticleTitle" content="其他通知">')
        self.assertEqual(monitor.full_title(short, page), '关于发布科研项目申报指南')
        self.assertEqual(monitor.full_title(short, '<title>错误</title>'), short)
        self.assertEqual(monitor.full_title(short, '<h1>关于发布科研项目<br>指南</h1>'),
                         '关于发布科研项目指南')

    @patch('monitor.time.sleep')
    def test_reuse_detail_and_preserve_id(self, wait):
        listing = '<li><a href="145508.html">关于发布科研项目...</a></li>'
        with patch('monitor.read_page', return_value='<title>关于发布科研项目指南</title>') as get:
            first = self.collect(listing)
            second = self.collect(listing)
            self.assertEqual(first['nsfc:145508']['title'], '关于发布科研项目指南')
            self.assertEqual(first, second)
            get.assert_called_once_with('https://www.nsfc.gov.cn/p1/3381/2824/145508.html', timeout=8)

    @patch('monitor.time.sleep')
    def test_detail_unavailable_keeps_listing(self, wait):
        listing = '<li><a href="145508.html">关于发布科研项目...</a></li>'
        with patch('sys.stderr'), patch('monitor.read_page', side_effect=TimeoutError()):
            self.assertEqual(self.collect(listing)['nsfc:145508']['title'], '关于发布科研项目...')
