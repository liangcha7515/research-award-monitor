"""Collect public NSFC guide links, keep an archive, render an offline-friendly HTML view."""
import argparse
import datetime as dt
import html
from http.client import HTTPException
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from sources import SOURCES, source_for, category
from topics import TOPICS, BY_TOPIC, matching, ENGINEERING_LEVEL, award_stage

SOURCE = 'https://www.nsfc.gov.cn/p1/3381/2824/zntg.html'
ARTICLE = re.compile(r'/p1/3381/2824/(\d+)\.html')
DATE = re.compile(r'(?<!\d)20\d{2}[-./]\d{2}[-./]\d{2}(?!\d)')
CST = dt.timezone(dt.timedelta(hours=8))
ROOT = Path(__file__).resolve().parent

def article(url):
    p = urlsplit(urljoin(SOURCE, url))
    m = ARTICLE.fullmatch(p.path)
    if p.scheme == 'https' and p.netloc == 'www.nsfc.gov.cn' and m:
        return 'nsfc:' + m[1], 'https://www.nsfc.gov.cn' + p.path
    return None

class Listing(HTMLParser):
    def __init__(self, resolve=article):
        super().__init__(convert_charrefs=True)
        self.resolve = resolve
        self.groups, self.current = [], None
        self.skip = 0
        self.recent = ""
        self.heading = False

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1
        if self.skip:
            return
        if tag == 'a':
            self.current = None
            self.heading = False
            a = dict(attrs)
            item = self.resolve(a.get('href') or '')
            if item:
                self.current = [item, a.get('title') or '', [], [], True, self.recent, []]
                self.groups.append(self.current)
        elif self.current and self.current[4] and tag in ('h1','h2','h3','h4','h5'):
            self.heading = True

    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self.skip:
            self.skip -= 1
        if self.current:
            if tag in ('h1','h2','h3','h4','h5'):
                self.heading = False
            if tag == 'a':
                self.current[4] = False
                self.heading = False
            if tag == 'li':
                self.current = None

    def handle_data(self, value):
        if not self.skip:
            self.recent = (self.recent + ' ' + value)[-240:]
        if self.current and not self.skip:
            self.current[2 if self.current[4] else 3].append(value)
            if self.current[4] and self.heading:
                self.current[6].append(value)

def parse(raw, resolve=article, preceding_date=False, strict_date=False):
    parser = Listing(resolve)
    parser.feed(raw)
    out = {}
    for (key, url), title, label, trail, _, before, heading in parser.groups:
        name = ' '.join(re.sub(r'<br\s*/?>', '', title or ''.join(heading) or ''.join(label), flags=re.I).split())
        explicitly = re.search(r'(?:发布时间|发布日期|发表时间|发布于)\s*[:：]?\s*(20\d{2}[-./]\d{2}[-./]\d{2})', ' '.join(label)) if strict_date else None
        if strict_date:
            name = re.split(r'\s*(?:发布时间|发布日期|发表时间|发布于)\s*[:：]?\s*20\d{2}[-./]\d{2}[-./]\d{2}', name, maxsplit=1)[0].strip()
        # Some official homepages place dates within the same anchor.
        inline = re.search(r'\s*[\[（(]?\s*(20\d{2}[-./]\d{2}[-./]\d{2})\s*[\]）)]?\s*$', name)
        prefix = re.match(r'^\s*[\[（(]?\s*(20\d{2}[-./]\d{2}[-./]\d{2})\s*[\]）)]?\s*', name)
        if prefix:
            name = name[prefix.end():].strip()
            inline = None
        match = prefix or inline
        if strict_date:
            # No extraction from prose or a nearby notice's publication date.
            trailing = re.match(r'^\s*(?:(?:发布时间|发布日期|发表时间)\s*[:：]?\s*)?(20\d{2}[-./]\d{2}[-./]\d{2})', ' '.join(trail))
            match = match or explicitly or trailing
        else:
            match = match or DATE.search(' '.join(trail)) or DATE.search(''.join(label))
        if inline:
            name = name[:inline.start()].strip()
        if not name or (strict_date and len(name) > 300):
            continue
        try:
            day = dt.date.fromisoformat(re.sub(r'[./]', '-', (match[1] if match.lastindex else match[0]))).isoformat() if match else None
        except ValueError:
            day = None
        if preceding_date:
            # The science cloud listing renders day/month/year ahead of each title.
            # Require its entire date widget; never infer a date from an adjacent notice.
            widget = re.search(r'(?<!\d)(\d{1,2})\s*/\s*(\d{1,2})\s*月\s*(20\d{2})\s*年\s*(20\d{2})\s*\.\s*(\d{1,2})\s*$', before)
            day = None
            if widget and widget[3] == widget[4] and int(widget[2]) == int(widget[5]):
                try:
                    day = dt.date(int(widget[3]), int(widget[2]), int(widget[1])).isoformat()
                except ValueError:
                    pass
        if key not in out or (day and not out[key]['published']):
            out[key] = dict(title=name, url=url, published=day)
    if not out:
        raise ValueError('官方列表未解析出任何合规文章；不覆盖存档。')
    return out

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_page(url, timeout=25):
    req = Request(url, headers={'User-Agent': 'ResearchWatch/0.2 (public science notices)'})
    try:
        response = build_opener(NoRedirect).open(req, timeout=timeout)
    except HTTPError as exc:
        exc.close()
        raise
    with response:
        if response.geturl() != url:
            raise ValueError('官方网页返回了非预期地址。')
        body = response.read(3_000_001)
        if len(body) > 3_000_000:
            raise ValueError('官方网页超出读取上限。')
        charset = response.headers.get_content_charset()
        if not charset:
            declared = re.search(br'<meta[^>]+charset\s*=\s*[\"\']?([a-zA-Z0-9_-]+)', body[:8192], re.I)
            charset = declared[1].decode('ascii') if declared else 'utf-8-sig'
        return body.decode(charset)


def fetch():
    for attempt, wait in enumerate((3, 9, None), start=1):
        try:
            return read_page(SOURCE)
        except (URLError, TimeoutError, ConnectionError, HTTPException) as exc:
            if isinstance(exc, HTTPError) and exc.code not in (408, 500, 502, 503, 504):
                raise
            if wait is None:
                raise
            print(f'第 {attempt} 次请求失败（{exc}），{wait} 秒后重试。', file=sys.stderr, flush=True)
            time.sleep(wait)


class ArticleTitle(HTMLParser):
    """Read the article heading only. The page body never enters the archive."""

    def __init__(self):
        super().__init__()
        self.candidates = []
        self.tag = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == 'meta':
            a = dict(attrs)
            name = (a.get('name') or a.get('property') or '').lower()
            if name in ('articletitle', 'og:title') and a.get('content'):
                self.candidates.append(a['content'])
        elif tag in ('title', 'h1', 'h2'):
            self.tag = tag
            self.parts = []

    def handle_data(self, value):
        if self.tag:
            self.parts.append(value)

    def handle_endtag(self, tag):
        if self.tag == tag:
            self.candidates.append(''.join(self.parts))
            self.tag = None


def is_short(title):
    return title.endswith(('...', '…'))


def completes(short, full):
    prefix = ''.join(short.rstrip('.…').split())
    compact = ''.join(full.split())
    return (len(prefix) >= 6 and len(compact) > len(prefix) and len(full) <= 300
            and not is_short(full) and compact.startswith(prefix))


def full_title(short, page):
    parser = ArticleTitle()
    parser.feed(page)
    matches = []
    for raw in parser.candidates:
        title = re.sub(r'<br\s*/?>', '', raw, flags=re.I)
        title = ' '.join(title.split())
        title = re.sub(r'\s*[-_|—]+\s*国家自然科学基金委员会(?:官网)?$', '', title)
        if completes(short, title):
            matches.append(title)
    return min(matches, key=len, default=short)


def expand_titles(found, old, reviewed, resolve=article):
    """Reuse completed titles and limit requests to matching NSFC article links."""
    remaining = 20
    for key, row in found.items():
        short = row['title']
        if not is_short(short):
            continue
        for known in (old, reviewed):
            candidate = known.get(key, {}).get('title', '')
            if completes(short, candidate):
                row['title'] = candidate
                break
        else:
            if not remaining or resolve(row['url']) != (key, row['url']):
                continue
            remaining -= 1
            time.sleep(1)
            try:
                row['title'] = full_title(short, read_page(row['url'], timeout=8))
            except (OSError, ValueError, HTTPException, LookupError) as exc:
                print(f'{key} 详情暂不可用，保留列表标题（{type(exc).__name__}）。', file=sys.stderr)
                if isinstance(exc, HTTPError) and exc.code in (403, 429, 503):
                    remaining = 0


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
        prev = items.get(key, {'published': None})
        items[key] = {**prev, **{k: v for k,v in row.items() if v is not None}}
    for key, row in verified.items():
        if key in items:
            for field in ('opens', 'deadline', 'note'):
                if field in row:
                    items[key][field] = row[field]
            if not items[key].get('published'):
                items[key]['published'] = row['published']
            if is_short(items[key]['title']) and completes(items[key]['title'], row['title']):
                items[key]['title'] = row['title']
    return items

def render(items, now, last_fetch, is_sample, health=None):
    esc = html.escape
    template = (ROOT / 'template.html').read_text(encoding='utf-8')
    cards = []
    ordered = sorted(items.items(), key=lambda kv: (kv[1].get('published') or '', kv[0]), reverse=True)
    for key, row in ordered:
        source = source_for(key)
        if source.article(row['url']) != (key, row['url']):
            raise ValueError('存档中存在无效的官方原文链接')
        kind = category(row['title'])
        tags = matching(source.id,row['title'])
        levels = ' '.join(dict.fromkeys(BY_TOPIC[t].level for t in tags)) or source.level
        engineering = any(t.startswith('E') for t in tags)
        stage = award_stage(row['title']) if engineering else ''
        topic_names = ' · '.join(BY_TOPIC[t].name for t in tags) or '其他历史通知'
        level_display = ' / '.join(levels.split())
        label = status(row, now)
        if not row.get('opens') and not row.get('deadline') and kind in ('科技奖励', '公示与管理', '人才与荣誉') and re.search(r'公示|名单|获奖|目录|结果|绩效|结题|验收|决定|备案', row['title']) and not re.search(r'申报|申请|提名|推荐工作|征集|评选', row['title']):
            label = '信息公告'
        if engineering and stage != '申报/提名' and not row.get('opens') and not row.get('deadline'):
            label = '信息公告'
        deadline = dt.datetime.fromisoformat(row['deadline']).astimezone(CST).strftime('%Y-%m-%d %H:%M') if row.get('deadline') else '待核对'
        opens = row.get('opens') or ''
        when = row.get('deadline') or ''
        note = '<p class="note">' + esc(row['note']) + '</p>' if row.get('note') else ''
        dates = (f'<span>开放 <b>{esc(opens or "待核对")}</b></span><span>截止 <b>{deadline}</b></span>'
                 if opens or when else '<span>请查阅设奖方原文，转发单位截止时间不等于行业截止时间</span>' if source.level == '高校转发' else '<span>申报时间请查阅原文</span>')
        cards.append(f'<li data-status="{label}" data-kind="{kind}" data-source="{source.id}" data-award-stage="{esc(stage)}" data-level="{levels}" data-topics="{" ".join(tags)}" data-opens="{esc(opens)}" data-end="{esc(when)}">'
                     f'<div class="meta"><span class="badge">{label}</span><span>{esc(level_display)} · {source.name}</span><span>{esc(stage or kind)}</span><span>发布于 {esc(row.get("published") or "待核对")}</span></div>'
                     f'<a class="title" href="{esc(row["url"])}" target="_blank" rel="noopener noreferrer">{esc(row["title"])}</a>'
                     f'<p class="topic-label">{esc(topic_names)}</p>{note}<small>{dates}</small></li>')
    info = ('离线预览 · 仅含人工核对的公告' if is_sample else
            '本次采集 · ' + dt.datetime.fromisoformat(last_fetch).astimezone(CST).strftime('%Y-%m-%d %H:%M'))
    source_cards = []
    for source in SOURCES:
        tally = sum(key.startswith(source.id + ':') for key in items)
        result = (health or {}).get(source.id, {})
        state = '示例' if is_sample and tally else result.get('state', '尚未验证')
        message = result.get('message', '')
        source_cards.append(
            f'<div class="source-card"><a href="{esc(source.url)}" target="_blank" rel="noopener noreferrer">{esc(source.name)}</a>'
            f'<div><strong>{tally}</strong> 条 · <span class="health" data-state="{esc(state)}">{esc(state)}</span></div>'
            f'<p>{esc(message)}</p></div>')
    topic_options = ''.join(f'<option value="{t.id}">{esc(t.level)} · {esc(t.name)}</option>' for t in TOPICS)
    topic_cards = []
    for t in TOPICS:
        count = sum(t.id in matching(source_for(k).id, row['title']) for k,row in items.items())
        ok = sum((health or {}).get(s,{}).get('state') in ('成功','部分成功') for s in t.sources)
        detail = ('公开渠道部分覆盖，内部推荐通知须核实' if t.id.startswith('C') else
                  ('已检查公开来源' if ok else '尚无已成功检查的关联来源'))
        topic_cards.append(f'<button type="button" class="topic" data-topic="{t.id}"><span>{esc(t.name)}</span><b>{count}</b><small>{detail}</small></button>')
    source_options = ''.join(f'<option value="{s.id}">{esc(s.name)}</option>' for s in SOURCES)
    topic_sections = []
    for level in ('股份公司级','济南市级','山东省级','国家级',ENGINEERING_LEVEL):
        group = ''.join(card for t,card in zip(TOPICS,topic_cards) if t.level == level)
        topic_sections.append(f'<h3>{level}</h3><div class="topic-grid">{group}</div>')
    template = (template.replace('@@SOURCES@@',''.join(source_cards))
                .replace('@@TOPIC_OPTIONS@@',topic_options).replace('@@SOURCE_OPTIONS@@',source_options)
                .replace('@@TOPICS@@',''.join(topic_sections)).replace('@@TOPIC_COUNT@@',str(len(TOPICS))))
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
        expand_titles(found, old, verified)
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
    shortened = sum(is_short(row['title']) for row in items.values())
    report(f'本次解析 {len(found)} 条，新增 {added} 条，更新 {changed} 条，历史累计 {len(items)} 条。'
           f'其中 {shortened} 条标题仍有省略。')


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--offline', action='store_true', help='use reviewed demonstration records, never modify live archive')
    cli.add_argument('--output', type=Path, default=Path('site'))
    cli.add_argument('--archive', type=Path, default=Path('archive/notices.json'))
    args = cli.parse_args()
    try:
        run(args.output, args.archive, args.offline)
    except (OSError, ValueError, LookupError, TypeError, HTTPException) as exc:
        report('本次运行失败，不能据此判断是否有新增公告。请检查采集日志。')
        raise SystemExit(f'{type(exc).__name__} — {exc}') from exc

if __name__ == '__main__':
    main()
