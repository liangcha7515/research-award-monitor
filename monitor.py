"""Collect public NSFC guide links, keep an archive, render an offline-friendly HTML view."""
import argparse
import datetime as dt
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

SOURCE = 'https://www.nsfc.gov.cn/p1/3381/2824/zntg.html'
ARTICLE = re.compile(r'/p1/3381/2824/(\d+)\.html')
DATE = re.compile(r'(?<!\d)20\d{2}-\d{2}-\d{2}(?!\d)')
CST = dt.timezone(dt.timedelta(hours=8))
ROOT = Path(__file__).resolve().parent

def article(url):
    p = urlsplit(urljoin(SOURCE, url))
    m = ARTICLE.fullmatch(p.path)
    if p.scheme == 'https' and p.netloc == 'www.nsfc.gov.cn' and m:
        return 'nsfc:' + m[1], 'https://www.nsfc.gov.cn' + p.path
    return None

class Listing(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.groups, self.current = [], None
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1
        if self.skip:
            return
        if tag == 'a':
            self.current = None
            a = dict(attrs)
            item = article(a.get('href') or '')
            if item:
                self.current = [item, a.get('title') or '', [], [], True]
                self.groups.append(self.current)

    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self.skip:
            self.skip -= 1
        if self.current:
            if tag == 'a':
                self.current[4] = False
            if tag == 'li':
                self.current = None

    def handle_data(self, value):
        if self.current and not self.skip:
            self.current[2 if self.current[4] else 3].append(value)

def parse(raw):
    parser = Listing()
    parser.feed(raw)
    out = {}
    for (key, url), title, label, trail, _ in parser.groups:
        name = ' '.join(re.sub(r'<br\s*/?>', '', title or ''.join(label), flags=re.I).split())
        match = DATE.search(' '.join(trail))
        if not name:
            continue
        try:
            day = dt.date.fromisoformat(match[0]).isoformat() if match else None
        except ValueError:
            day = None
        if key not in out or (day and not out[key]['published']):
            out[key] = dict(title=name, url=url, published=day)
    if not out:
        raise ValueError('官方列表未解析出任何合规文章；不覆盖存档。')
    return out

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_listing():
    req = Request(SOURCE, headers={'User-Agent': 'ResearchWatch/0.2 (public science notices)'})
    with build_opener(NoRedirect).open(req, timeout=25) as response:
        if response.geturl() != SOURCE:
            raise ValueError('官方网页返回了非预期地址。')
        body = response.read(3_000_001)
        if len(body) > 3_000_000:
            raise ValueError('列表超出读取上限。')
        return body.decode(response.headers.get_content_charset() or 'utf-8-sig')


def fetch():
    for attempt, wait in enumerate((3, 9, None), start=1):
        try:
            return read_listing()
        except (URLError, TimeoutError, ConnectionError) as exc:
            if isinstance(exc, HTTPError) and exc.code not in (408, 500, 502, 503, 504):
                raise
            if wait is None:
                raise
            print(f'第 {attempt} 次请求失败（{exc}），{wait} 秒后重试。', file=sys.stderr, flush=True)
            time.sleep(wait)

def status(row, now):
    start, end = row.get('opens'), row.get('deadline')
    if end and now >= dt.datetime.fromisoformat(end):
        return '已截止'
    if start and now.astimezone(CST).date() < dt.date.fromisoformat(start):
        return '未开始'
    return '申报中' if start and end else '日期待核对'

def merged(old, new, verified):
    # Reapply review-only fields from the current file so corrections can be withdrawn.
    items = {k: {field: v.get(field) for field in ('title', 'url', 'published')} for k, v in old.items()}
    for key, row in new.items():
        prev = items.get(key, {})
        items[key] = {**prev, **{k: v for k,v in row.items() if v is not None}}
    for key, row in verified.items():
        if key in items:
            for field in ('opens', 'deadline', 'note'):
                if field in row:
                    items[key][field] = row[field]
            if not items[key].get('published'):
                items[key]['published'] = row['published']
            if items[key]['title'].endswith(('...', '…')):
                items[key]['title'] = row['title']
    return items

def render(items, now, last_fetch, is_sample):
    esc = html.escape
    template = (ROOT / 'template.html').read_text(encoding='utf-8')
    cards = []
    ordered = sorted(items.items(), key=lambda kv: (kv[1].get('published') or '', kv[0]), reverse=True)
    for key, row in ordered:
        if article(row['url']) != (key, row['url']):
            raise ValueError('存档中存在无效的官方原文链接')
        label = status(row, now)
        deadline = dt.datetime.fromisoformat(row['deadline']).astimezone(CST).strftime('%Y-%m-%d %H:%M') if row.get('deadline') else '待核对'
        opens = row.get('opens') or ''
        when = row.get('deadline') or ''
        note = '<p class="note">' + esc(row['note']) + '</p>' if row.get('note') else ''
        dates = (f'<span>开放 <b>{esc(opens or "待核对")}</b></span><span>截止 <b>{deadline}</b></span>'
                 if opens or when else '<span>申报时间请查阅原文</span>')
        cards.append(f'<li data-status="{label}" data-opens="{esc(opens)}" data-end="{esc(when)}">'
                     f'<div class="meta"><span class="badge">{label}</span><span>发布于 {esc(row.get("published") or "待核对")}</span></div>'
                     f'<a class="title" href="{esc(row["url"])}" target="_blank" rel="noopener noreferrer">{esc(row["title"])}</a>'
                     f'{note}<small>{dates}</small></li>')
    info = ('离线预览 · 仅含人工核对的公告' if is_sample else
            '本次采集成功 · ' + dt.datetime.fromisoformat(last_fetch).astimezone(CST).strftime('%Y-%m-%d %H:%M'))
    return template.replace('@@INFO@@', info).replace('@@COUNT@@', str(len(cards))).replace('@@UPDATED@@', now.astimezone(CST).strftime('%Y-%m-%d %H:%M')).replace('@@ROWS@@', '\n'.join(cards))

def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(path)

def report(line):
    print(line)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as output:
            output.write(line + '\n')


def run(output, archive, offline=False):
    verified = json.loads((ROOT / 'verified.json').read_text(encoding='utf-8'))
    if archive.resolve() in ((output / 'notices.json').resolve(), (output / 'index.html').resolve()):
        raise ValueError('输出文件不能覆盖归档。')
    if offline:
        items, last = verified, None
    else:
        data = json.loads(archive.read_text(encoding='utf-8')) if archive.exists() else {'items': {}}
        if data.get('sample') or not isinstance(data.get('items'), dict):
            raise ValueError('请检查历史归档格式，勿导入离线示例。')
        old = data['items']
        found = parse(fetch())
        items = merged(old, found, verified)
        last = dt.datetime.now(dt.timezone.utc).isoformat()
    now = dt.datetime.now(dt.timezone.utc)
    dashboard = render(items, now, last, offline)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'index.html').write_text(dashboard, encoding='utf-8')
    record = {'sample': offline, 'last_success': last, 'items': items}
    write_json(output / 'notices.json', record)
    if offline:
        report(f'离线预览共 {len(items)} 条，未请求官网，未更新归档。')
        return
    if items != old:
        # Keep the collection timestamp in the artifact only. No daily no-op commits.
        write_json(archive, {'sample': False, 'items': items})
    added = len(items.keys() - old.keys())
    changed = sum(items[k] != old[k] for k in old)
    report(f'本次解析 {len(found)} 条，新增 {added} 条，更新 {changed} 条，历史累计 {len(items)} 条。')


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--offline', action='store_true', help='use reviewed demonstration records, never modify live archive')
    cli.add_argument('--output', type=Path, default=Path('site'))
    cli.add_argument('--archive', type=Path, default=Path('archive/notices.json'))
    args = cli.parse_args()
    try:
        run(args.output, args.archive, args.offline)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        report('本次运行失败，不能据此判断是否有新增公告。请检查采集日志。')
        raise SystemExit(f'{type(exc).__name__} — {exc}') from exc

if __name__ == '__main__':
    main()
