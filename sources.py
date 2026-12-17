"""Public, allowlisted notice sources. Levels describe the publishing body."""
from dataclasses import dataclass
import re
from urllib.parse import urljoin, urlsplit


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    level: str
    url: str
    # Each rule produces a stable ID from the captured article identifier.
    rules: tuple[tuple[str, str], ...]
    include_all: bool = False
    limit: int = 50
    extra_urls: tuple[str, ...] = ()
    render_dynamic: bool = False

    def article(self, url):
        try:
            p = urlsplit(urljoin(self.url, url))
        except ValueError:
            return None
        if p.scheme not in ('https', 'http'):
            return None
        for host, pattern in self.rules:
            m = re.fullmatch(pattern, p.path)
            if p.netloc == host and m:
                return self.id + ':' + m[1], 'https://' + host + p.path
        return None


SOURCES = (
    Source('nsfc', '国家自然科学基金委', '国家级',
           'https://www.nsfc.gov.cn/p1/3381/2824/zntg.html',
           (('www.nsfc.gov.cn', r'/p1/3381/2824/(\d+)\.html'),), True),
    Source('most', '国家科技管理信息系统', '国家级',
           'https://service.most.gov.cn/index/',
           (('service.most.gov.cn', r'/kjjh_tztg_all/20\d{6}/(\d+)\.html'),), True, render_dynamic=True),
    Source('nosta', '国家科学技术奖励工作办公室', '国家级',
           'https://www.nosta.gov.cn/pc/zh/index.shtml',
           (('www.nosta.gov.cn', r'/pc/zh/yclm/tzgg/(\d+)\.shtml'),
            ('www.most.gov.cn', r'/ztzl/gjkxjsjldh/jldh\d+/jlgb/\d+/t\d+_(\d+)\.html'))),
    Source('sd', '山东省科学技术厅', '山东省级',
           'https://kjt.shandong.gov.cn/',
           (('kjt.shandong.gov.cn', r'/art/20\d{2}/\d{1,2}/\d{1,2}/art_13360_(\d+)\.html'),)),
    Source('sdcloud', '山东省科技云平台', '山东省级',
           'https://cloud.kjt.shandong.gov.cn/newportal/channels/ch00018/',
           (('cloud.kjt.shandong.gov.cn', r'/newportal/articles/ch00018/20\d{4}/([a-f0-9-]+)\.shtml'),), limit=40),
    Source('jn', '济南市科学技术局', '济南市级',
           'https://jnsti.jinan.gov.cn/',
           (('jnsti.jinan.gov.cn', r'/col/col(?:13061|11650)/art/20\d{2}/art_([a-f0-9]+)\.html'),),
           extra_urls=('https://jnsti.jinan.gov.cn/col/col13061/index.html', 'https://jnsti.jinan.gov.cn/col/col11650/index.html'), render_dynamic=True),
    Source('jnhrss', '济南市人社局', '济南市级',
           'https://jnhrss.jinan.gov.cn/',
           (('jnhrss.jinan.gov.cn', r'/col/col\d+/art/20\d{2}/art_([a-f0-9]+)\.html'),
            ('jnhrss.jinan.gov.cn', r'/art/20\d{2}/\d{1,2}/\d{1,2}/art_\d+_(\d+)\.html')),
           extra_urls=('https://jnhrss.jinan.gov.cn/col/col18578/index.html','https://jnhrss.jinan.gov.cn/col/col18309/index.html'), render_dynamic=True),
    Source('crs', '中国铁道学会', '行业学会',
           'https://www.crs.org.cn/tzgg1.jhtml',
           (('www.crs.org.cn', r'/[a-zA-Z0-9_]+/(\d+)\.jhtml'),)),
    Source('crcc', '中国铁建公开官网', '股份公司级',
           'https://www.crcc.cn/',
           (('www.crcc.cn', r'/col/col\d+/art/20\d{2}/art_([a-f0-9]+)\.html'),)),
    Source('cast', '中国科协组织人才', '国家级',
           'https://www.cast.org.cn/xw/tzgg/ZZRC/',
           (('www.cast.org.cn', r'/xw/tzgg/ZZRC/art/20\d{2}/art_([a-f0-9]+)\.html'),), render_dynamic=True),
    Source('casttalent', '中国科协培训和人才服务中心', '国家级',
           'https://rczx.cast.org.cn/sy/tzgg/index.html',
           (('rczx.cast.org.cn', r'/sy/tzgg/art/20\d{2}/art_([a-f0-9]+)\.html'),), render_dynamic=True),
    Source('sdhrss', '山东省人社厅', '山东省级',
           'https://hrss.shandong.gov.cn/',
           (('hrss.shandong.gov.cn', r'/art/20\d{2}/\d{1,2}/\d{1,2}/art_\d+_(\d+)\.html'),
            ('hrss.shandong.gov.cn', r'/(?:[^/]+/)*t20\d{6}_(\d+)\.html'))),
    Source('jinan', '济南市政府人才公开信息', '济南市级',
           'https://www.jinan.gov.cn/zt/2025nzt/yhyshj/rcbf/qzzp/index.html',
           (('www.jinan.gov.cn', r'/zt/2025nzt/yhyshj/rcbf/[^/]+/art/20\d{2}/art_([a-f0-9]+)\.html'),), render_dynamic=True),
)
BY_ID = {s.id: s for s in SOURCES}


def source_for(key):
    return BY_ID[key.split(':', 1)[0]]


EXCLUDE = re.compile(r'招标|竞争性磋商|竞争性谈判|采购公告|采购项目|成交公告|代理机构遴选|中标公告|门户网站临时下线')
RELEVANT = re.compile(r'申报|申请|项目|课题|研发|基金|科技奖励|科学技术奖|科技奖|获奖|提名|推荐|评选|表彰|人才|科技工作者|科技成果|技术成果|技术转移|创新券|共享券|揭榜|征集|创新平台')


def relevant(source, title):
    return source.include_all or (not EXCLUDE.search(title) and bool(RELEVANT.search(title)))


def category(title):
    if re.search(r'科技奖励|科学技术奖|科技奖|获奖|奖励目录|奖项|奖目录|技术发明奖|科技进步奖|自然科学奖', title):
        return '科技奖励'
    if re.search(r'人才|科技工作者|表彰|评选|青年科技|专家|荣誉', title):
        return '人才与荣誉'
    if re.search(r'公示|立项|评审|绩效|验收|结题|登记|备案|结果|名单', title):
        return '公示与管理'
    if re.search(r'申报|申请|项目|课题|研发|基金|揭榜|征集|指南', title):
        return '科研项目'
    return '其他通知'
