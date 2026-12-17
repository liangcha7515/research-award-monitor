"""Collect independent public sources and preserve data on individual failures."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import json
from pathlib import Path
import sys
import time
from http.client import HTTPException
from urllib.error import HTTPError

import monitor as core
from sources import SOURCES
from topics import matching

ERRORS = (OSError, ValueError, LookupError, TypeError, HTTPException)

def subset(rows, source_id):
    return {k:v for k,v in rows.items() if k.startswith(source_id + ':')}


def get_list(source):
    # Never circumvent authorization or rate limits; each source can fail independently.
    for attempt in range(2):
        try:
            return core.read_page(source.url, timeout=18)
        except (OSError, HTTPException) as exc:
            if attempt or (isinstance(exc, HTTPError) and exc.code not in (408,500,502,503,504)):
                raise
            time.sleep(3)


def collect(source, old, reviewed):
    previous = subset(old, source.id)
    try:
        raw = get_list(source)
        candidates = dict(list(core.parse(raw, source.article).items())[:source.limit])
        # Only expand candidates plausibly relevant to the agreed topics; cached titles
        # from earlier runs retain priority. Do not download unrelated articles.
        found = {k:v for k,v in candidates.items()
                 if matching(source.id, v['title']) or k in previous}
        core.expand_titles(found, previous, reviewed, source.article)
        found = {k:v for k,v in found.items() if matching(source.id,v['title']) or k in previous}
        merged = core.merged(previous, found, reviewed)
        added = len(merged.keys() - previous.keys())
        changed = sum(merged[k] != previous[k] for k in previous)
        health = dict(state='成功', scanned=len(candidates), matched=len(found),
                      new=added, updated=changed,
                      message=f'读取 {len(candidates)} 条，匹配 {len(found)} 条，新增 {added} 条，更新 {changed} 条。')
        return merged, health
    except ERRORS as exc:
        detail = f'HTTP {exc.code}' if isinstance(exc, HTTPError) else type(exc).__name__
        # Avoid storing response bodies or internal URLs.
        print(f'{source.id}: {detail}',file=sys.stderr,flush=True)
        return previous, dict(state='失败',scanned=None,matched=None,new=None,updated=None,
                            message=f'{detail}，保留此前记录。')


def run(output, archive, offline=False, sources=SOURCES):
    reviewed = json.loads((core.ROOT/'verified.json').read_text(encoding='utf-8'))
    if archive.resolve() in ((output/'notices.json').resolve(), (output/'index.html').resolve()):
        raise ValueError('输出文件不能覆盖归档')
    if offline:
        items, health = reviewed, {}
    else:
        data = json.loads(archive.read_text(encoding='utf-8')) if archive.exists() else {'items':{}}
        if data.get('sample') or not isinstance(data.get('items'),dict):
            raise ValueError('归档格式错误')
        old = data['items']
        items, health = dict(old), {}
        # At most four hosts concurrently. Each adapter performs bounded, read-only requests.
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = pool.map(lambda s: collect(s, old, reviewed), sources)
            for source,(rows,result) in zip(sources,results):
                items.update(rows)
                health[source.id] = result
                core.report(f"{source.name} [{result['state']}] {result['message']}")
    now = dt.datetime.now(dt.timezone.utc)
    output.mkdir(parents=True,exist_ok=True)
    dashboard = core.render(items, now, now.isoformat(), offline, health)
    (output/'index.html').write_text(dashboard, encoding='utf-8')
    core.write_json(output/'notices.json',dict(sample=offline, checked_at=now.isoformat(), sources=health, items=items))
    if not offline and items != old:
        core.write_json(archive,dict(sample=False,items=items))
    if not offline:
        ok=sum(r['state']=='成功' for r in health.values())
        core.report(f'来源成功 {ok}/{len(health)}，历史累计 {len(items)} 条。失败来源不能判断是否有新增公告。')
        return 0 if ok else 1
    return 0

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--offline',action='store_true')
    cli.add_argument('--output',type=Path,default=Path('site'))
    cli.add_argument('--archive',type=Path,default=Path('archive/notices.json'))
    args=cli.parse_args()
    raise SystemExit(run(args.output,args.archive,args.offline))
