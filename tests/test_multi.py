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
        self.assertEqual(len(TOPICS),31)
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

    def test_engineering_sources_and_title_matching(self):
        from topics import award_stage, ENGINEERING_TOPICS
        from sources import SOURCES
        self.assertEqual(len(ENGINEERING_TOPICS),12)
        self.assertEqual(len({s.id for s in SOURCES}),len(SOURCES))
        for topic in ENGINEERING_TOPICS:
            self.assertTrue(all(i in BY_ID for i in topic.sources))
        examples = (
            ('crs','中国铁道学会关于2026年度“中国铁道学会科学技术奖”推荐工作的通知','E1'),
            ('chts','关于申报“2026年度中国公路学会科学技术奖”的通知','E2'),
            ('cacem','关于开展2026年工程建设科学技术奖提名工作的通知','E4'),
            ('bucea','关于组织申报2026年度“华夏建设科学技术奖”项目的通知','E4'),
            ('csrme','关于2026年度中国岩石力学与工程学会科学技术奖推荐工作的通知','E5'),
            ('hhu','关于组织开展2026年度大禹水利科学技术奖提名工作的通知','E6'),
            ('usts','关于组织申报2026地理信息科学技术奖的通知','E7'),
            ('csm','关于申报2027年中国钢铁工业协会中国金属学会冶金科学技术奖的通知','E8'),
            ('cmes','关于2026年度机械工业科学技术奖提名工作的通知','E9'),
            ('cie','关于2026中国电子学会科学技术奖提名推荐工作的通知','E10'),
            ('cses','关于2026年度环境保护科学技术奖提名工作的通知','E11'),
            ('ciesc','关于开展2026年度中国化工学会科学技术奖提名工作的通知','E12'),
        )
        for source,title,topic in examples:
            self.assertIn(topic,matching(source,title))
            self.assertEqual(award_stage(title),'申报/提名')
        self.assertEqual(matching('cbmf','建材科技奖颁奖典礼采购公告'),[])
        self.assertEqual(matching('bucea','关于组织推荐华夏建设科学技术奖专家入库的通知'),[])
        self.assertEqual(award_stage('2026年度中国公路学会科学技术奖申报项目公示'),'结果/公示')
        self.assertEqual(award_stage('中国公路学会科技奖奖励办法'),'规则/其他')

    def test_query_article_canonical(self):
        source=BY_ID['cacem']
        valid='https://www.cacem.com.cn/index.php?a=show&c=index&catid=126&id=4948&m=content'
        key,url=source.article(valid)
        self.assertEqual(key,'cacem:4948')
        self.assertEqual(source.article(url),(key,url))
        self.assertEqual(url,valid)
        self.assertIsNone(source.article(valid+'&id=1'))
        self.assertIsNone(source.article(valid.replace('www.cacem.com.cn','fake.example')))
        self.assertIsNone(source.article(valid.replace('catid=126','catid=127')))
        self.assertIsNone(source.article(valid+'&next=https://example.org'))

    def test_engineering_stage_and_strict_parser(self):
        src=BY_ID['chts']
        html='<li><a href="/kjpj/KJJL/art/2026/art_abc.html"><h3>中国公路学会科技奖申报通知</h3><p>通知介绍，曾于2025-11-11召开会议</p></a>2026-03-26</li><li><a href="/kjpj/KJJL/art/2026/art_def.html"><h3>科技奖公示</h3><p>2025-11-11召开会议</p></a></li>'
        rows=core.parse(html,src.article,strict_date=True)
        self.assertEqual(rows['chts:abc']['title'],'中国公路学会科技奖申报通知')
        self.assertEqual(rows['chts:abc']['published'],'2026-03-26')
        self.assertIsNone(rows['chts:def']['published'])
        page=core.render(rows,dt.datetime(2026,12,17,tzinfo=dt.timezone.utc),None,True)
        self.assertIn('data-award-stage="申报/提名"',page)
        self.assertIn('行业奖项',page)
        self.assertIn('31项监测主题',page)
