from dataclasses import replace
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import monitor as core
import multi_monitor as multi
from sources import BY_ID
from topics import TOPICS, matching

class MultiTests(unittest.TestCase):
    def test_registry_and_matching(self):
        self.assertEqual(len(TOPICS),19)
        self.assertEqual(matching('jn','关于发布济南市科技计划“揭榜挂帅”榜单的通知'),['J1'])
        self.assertEqual(matching('jn','转发山东省重点研发计划指南'),['S1'])
        self.assertEqual(matching('crs','中国铁道学会铁路青年人才托举工程入选名单'),['C2'])
        self.assertEqual(matching('cast','中国科协青年人才托举工程评审项目采购公告'),[])
        self.assertEqual(matching('nsfc','国家重点研发计划项目'),['N1'])

    def test_allowlisted_sources_and_inline_date(self):
        for source_id, href, title in (
            ('sd','https://kjt.shandong.gov.cn/art/2026/9/1/art_13360_10339350.html','山东省重点研发计划申报'),
            ('jn','/col/col13061/art/2026/art_11a9cb57d9804d01914fad2b4c57af40.html','济南市揭榜挂帅'),
            ('most','/kjjh_tztg_all/20261204/5958.html','国家重点研发计划'),
            ('crs','/kjjltzgg/37689.jhtml','铁路青年人才托举工程'),
        ):
            source=BY_ID[source_id]
            rows=core.parse(f'<li><a href="{href}">2026-09-01 {title}</a></li><a href="https://example.org{href}">不可信</a>',source.article)
            row=next(iter(rows.values()))
            self.assertEqual(len(rows),1)
            self.assertEqual(row['published'],'2026-09-01')
            self.assertEqual(row['title'],title)

    def test_failure_isolation_and_no_duplicate(self):
        nsfc,jn=BY_ID['nsfc'],replace(BY_ID['jn'],extra_urls=())
        raw={nsfc.id:'<li><a href="/p1/3381/2824/123.html">国家自然科学基金指南</a></li>',
             jn.id:'<li><a href="/col/col13061/art/2026/art_abc.html">关于揭榜挂帅的通知</a></li>'}
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/'site'; archive=Path(directory)/'archive.json'
            with patch('multi_monitor.get_list',side_effect=lambda s: raw[s.id]):
                self.assertEqual(multi.run(output,archive,sources=(nsfc,jn)),0)
            baseline=archive.read_bytes()
            def fail_jn(s):
                if s.id=='jn': raise TimeoutError()
                return raw[s.id]
            with patch('multi_monitor.get_list',side_effect=fail_jn):
                self.assertEqual(multi.run(output,archive,sources=(nsfc,jn)),0)
            self.assertEqual(archive.read_bytes(),baseline)
            snapshot=json.loads((output/'notices.json').read_text())
            self.assertEqual(snapshot['sources']['jn']['state'],'失败')
            self.assertEqual(snapshot['sources']['nsfc']['new'],0)
            self.assertEqual(len(snapshot['items']),2)
            self.assertIn('济南市“揭榜挂帅”项目',(output/'index.html').read_text())
            with patch('multi_monitor.get_list',side_effect=TimeoutError()):
                self.assertEqual(multi.run(output,archive,sources=(nsfc,jn)),1)
            self.assertEqual(archive.read_bytes(),baseline)

    def test_cloud_date_widget(self):
        source=BY_ID['sdcloud']
        raw='<li><div>15/ <span>12月</span> <span>2026年</span> <span>2026.12</span></div><a href="/newportal/articles/ch00018/202612/abc.shtml">重点研发计划</a></li><li><a href="/newportal/articles/ch00018/202612/def.shtml">自然科学基金</a></li>'
        rows=core.parse(raw,source.article,preceding_date=True)
        self.assertEqual(rows['sdcloud:abc']['published'],'2026-12-15')
        self.assertIsNone(rows['sdcloud:def']['published'])

    def test_public_dynamic_only(self):
        source=BY_ID['cast']
        raw='<a href="/xw/tzgg/ZZRC/art/2026/art_abc.html">中国科协青年人才托举工程</a>'
        with patch('multi_monitor.get_list',return_value='<html></html>'), patch('multi_monitor.render_list',return_value=raw) as fallback:
            rows=multi.parse_list(source)
            self.assertIn('cast:abc',rows)
            fallback.assert_called_once()
        with patch('multi_monitor.get_list',return_value='<html>安全验证</html>'), patch('multi_monitor.render_list') as fallback:
            with self.assertRaises(ValueError):
                multi.parse_list(source)
            fallback.assert_not_called()
