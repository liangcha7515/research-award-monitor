"""Optional browser checks on a local fixture. No external network or login."""
import datetime as dt
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from monitor import CST, render

CHROME = shutil.which('google-chrome')
CHECKS = """
<script>
(() => {
  const input = document.getElementById('search');
  const state = document.getElementById('status');
  const visible = () => document.querySelectorAll('#notices li:not([hidden])').length;
  const check = (ok, step) => {
    if (!ok) {
      document.body.dataset.failure = step;
      throw Error(step);
    }
  };
  check(document.documentElement.scrollWidth <= window.innerWidth, 'overflow');
  check(visible() === 3, 'initial');
  input.value = '波兰';
  input.dispatchEvent(new Event('input'));
  check(visible() === 1, 'search');
  state.value = '申报中';
  state.dispatchEvent(new Event('change'));
  check(visible() === 0 && !document.getElementById('empty').hidden, 'empty');
  Date.now = () => Date.parse('2026-12-31T16:00:00Z');
  refresh();
  check(visible() === 1, 'opens');
  Date.now = () => Date.parse('2027-03-22T08:00:00Z');
  refresh();
  check(visible() === 0, 'deadline');
  state.value = '已截止';
  state.dispatchEvent(new Event('change'));
  check(visible() === 1, 'closed');
  document.body.dataset.passed = 'ok';
})();
</script>
"""


@unittest.skipUnless(CHROME, 'Optional UI smoke test requires google-chrome')
class BrowserTests(unittest.TestCase):
    def test_filters_and_china_time(self):
        # Use stable fixtures, so adding or removing reviews does not break the test.
        rows = {}
        for i, title in enumerate(('波兰合作', '科学项目', '其他公告'), 1):
            rows[f'nsfc:{i}'] = dict(title=title, url=f'https://www.nsfc.gov.cn/p1/3381/2824/{i}.html')
        rows['nsfc:1'].update(opens='2027-01-01', deadline='2027-03-22T16:00:00+08:00')
        page = render(rows, dt.datetime(2026, 12, 17, tzinfo=CST), None, True)
        page = page.replace('<head>', '<head><script>Date.now = () => Date.parse("2026-12-17T00:00:00Z")</script>')
        page = page.replace('</body>', CHECKS + '</body>')
        for width in (390, 1152):
            with self.subTest(width=width), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'preview.html'
                path.write_text(page, encoding='utf-8')
                result = subprocess.run(
                    [CHROME, '--headless', '--disable-gpu', '--no-first-run',
                     '--disable-background-networking', '--dump-dom',
                     f'--window-size={width},850', f'--user-data-dir={tmp}/profile', path.as_uri()],
                    capture_output=True, timeout=30, encoding='utf-8', errors='replace')
                self.assertEqual(result.returncode, 0, result.stderr[-500:])
                body = result.stdout.partition('<body')[2].partition('>')[0]
                self.assertIn('data-passed="ok"', body, f'Browser check failed at width {width}: {body}')
