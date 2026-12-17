"""Public, allowlisted notice sources. Levels describe the publishing body."""
from dataclasses import dataclass
import re
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit, urlunsplit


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
    # Explicit query-based article formats (host, path, fixed parameters, article ID key).
    query_rules: tuple[tuple[str, str, tuple[tuple[str,str], ...], str], ...] = ()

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
        for host, path, fixed, id_key in self.query_rules:
            if p.netloc != host or p.path != path:
                continue
            try:
                params = parse_qs(p.query, strict_parsing=True, max_num_fields=10)
            except ValueError:
                continue
            if set(params) != {id_key, *(k for k,_ in fixed)} or any(len(v) != 1 for v in params.values()):
                continue
            if any(params.get(k) != [v] for k,v in fixed):
                continue
            ident = params[id_key][0]
            if not re.fullmatch(r'[0-9]{1,16}', ident):
                continue
            query = urlencode(sorted([(k,v[0]) for k,v in params.items()]))
            return self.id + ':' + ident, urlunsplit(('https', host, path, query, ''))
        return None


INDUSTRY = '行业学会/协会'
FORWARD = '高校转发'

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
           (('www.crs.org.cn', r'/[a-zA-Z0-9_]+/(\d+)\.jhtml'),), extra_urls=('https://www.crs.org.cn/kjjltzgg.jhtml',)),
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
    # National engineering societies/associations. Each listing and article family
    # was identified from the organization's public site or its published notices.
    Source('chts','中国公路学会',INDUSTRY,
           'https://www.chts.cn/kjpj/KJJL/index.html',
           (('www.chts.cn',r'/kjpj/KJJL/art/20\d{2}/art_([a-f0-9]+)\.html'),),render_dynamic=True),
    Source('cctaw','中国交通运输协会',INDUSTRY,
           'https://www.cctaw.cn/jishu/zhuanjia/jiangli/',
           (('www.cctaw.cn',r'/jishu/zhuanjia/jiangli/(\d+)\.html'),)),
    Source('camet','中国城市轨道交通协会',INDUSTRY,
           'https://www.camet.org.cn/zcpj/tzgg/index.shtml',
           (('www.camet.org.cn',r'/(?:zcpj/tzgg|sy/ggtz|sy/xhfb)/(\d+)\.shtml'),),render_dynamic=True),
    Source('cces','中国土木工程学会',INDUSTRY,
           'https://www.cces.net.cn/html/tm/',
           (('www.cces.net.cn',r'/html/tm/\d+/\d+/content/(\d+)\.html'),
            ('cces.net.cn',r'/html/tm/\d+/\d+/content/(\d+)\.html')),render_dynamic=True),
    Source('asc','中国建筑学会',INDUSTRY,
           'https://www.chinaasc.org.cn/news/kjj/tongzhigonggao/',
           (('www.chinaasc.org.cn',r'/news/(\d+)\.html'),),
           extra_urls=('https://www.chinaasc.org.cn/news/',)),
    Source('cacem','中国施工企业管理协会',INDUSTRY,
           'https://www.cacem.com.cn/index.php?a=lists&c=index&catid=126&m=content',
           (),query_rules=(('www.cacem.com.cn','/index.php',
                             (('a','show'),('c','index'),('catid','126'),('m','content')),'id'),)),
    Source('zgjzy','中国建筑业协会',INDUSTRY,
           'https://www.zgjzy.org.cn/newsList/19/1.html',
           (('www.zgjzy.org.cn',r'/menu\d+/newsDetail/(\d+)\.html'),)),
    Source('csrme','中国岩石力学与工程学会',INDUSTRY,
           'https://www.csrme.com/About/Content/index/cateid/327.do',
           (('www.csrme.com',r'/[A-Za-z]+/Content/show/id/(\d+)\.do'),
            ('geti.csrme.com',r'/[A-Za-z]+/Content/show/id/(\d+)\.do'),
            ('geoev.csrme.com',r'/[A-Za-z]+/Content/show/id/(\d+)\.do'))),
    Source('csgpc','中国测绘学会',INDUSTRY,
           'https://www.csgpc.org/list/95.html',
           (('www.csgpc.org',r'/detail/(\d+)\.html'),),
           extra_urls=('https://www.csgpc.org/list/133.html',)),
    Source('csee','中国电机工程学会',INDUSTRY,
           'https://www.csee.org.cn/',
           (('www.csee.org.cn',r'/front/content/(\d+)'),
            ('www.csee.org.cn',r'/portal/[A-Za-z0-9_]+/20\d{6}/(\d+)\.html')),render_dynamic=True),
    Source('cbmf','中国建筑材料联合会',INDUSTRY,
           'https://www.cbmf.org/kjcx/kxjsj/',
           (('www.cbmf.org',r'/c/20\d{2}/\d{2}/\d{2}/(\d+)\.shtml'),)),
    Source('its','中国智能交通协会',INDUSTRY,
           'https://www.its-china.org.cn/dl/ZkUinvmKAx.html',
           (('www.its-china.org.cn',r'/ds/([a-zA-Z0-9]+)\.html'),
            ('its-china.org.cn',r'/ds/([a-zA-Z0-9]+)\.html')),render_dynamic=True),
    Source('cncscs','中国钢结构协会',INDUSTRY,
           'https://www.cncscs.cn/list.html?id=24',
           (),query_rules=(('www.cncscs.cn','/detail_l.html',(('id','24'),),'contentId'),)),
    Source('zgsz','中国市政工程协会',INDUSTRY,
           'https://www.zgsz.org.cn/h-nr-j-4_13.html',
           (('www.zgsz.org.cn',r'/h-nd-(\d+)\.html'),)),
    Source('chinaeda','中国勘察设计协会',INDUSTRY,
           'https://www.chinaeda.org.cn/channels/180.html?id=180',
           (('www.chinaeda.org.cn',r'/contents/\d+/(\d+)\.html'),),render_dynamic=True),
    Source('cmes','中国机械工程学会',INDUSTRY,
           'https://www.cmes.org/cmes/award/jianglitzgg/index.html',
           (('www.cmes.org',r'/(?:cmes/)?(?:jianglitzgg|notice|dynamic)/([a-f0-9]+)\.html'),),render_dynamic=True),
    Source('cses','中国环境科学学会',INDUSTRY,
           'https://www.chinacses.org/site/term/145.html',
           (('www.chinacses.org',r'/site/content/(\d+)\.html'),
            ('app.chinacses.org.cn',r'/site/content/(\d+)\.html')),render_dynamic=True),
    Source('csm','中国金属学会',INDUSTRY,
           'https://www.csm.org.cn/col/col6291/index.html',
           (('www.csm.org.cn',r'/col/col(?:6291|8038)/art/20\d{2}/art_([a-f0-9]+)\.html'),),render_dynamic=True),
    Source('cie','中国电子学会',INDUSTRY,
           'https://www.cie.org.cn/43/',
           (('www.cie.org.cn',r'/list_43/(\d+)\.html'),)),
    Source('ces','中国电工技术学会',INDUSTRY,
           'https://www.ces.org.cn/html/category/17060182-1.htm',
           (('www.ces.org.cn',r'/html/report/(\d+)-\d+\.htm'),)),
    Source('ciesc','中国化工学会',INDUSTRY,
           'https://www.ciesc.cn/site/term/38.html',
           (('www.ciesc.cn',r'/site/content/(\d+)\.html'),)),
    Source('cic','中国通信学会',INDUSTRY,
           'https://px.china-cic.cn/list/53/20',
           (('px.china-cic.cn',r'/[Dd]etail/\d+/\d+/(\d+)/?'),),
           extra_urls=('https://px.china-cic.cn/list/13/20',)),
    Source('cwec','中国水利企业协会',INDUSTRY,
           'https://www.cwec.org.cn/index.php/cate/521.html',
           (('www.cwec.org.cn',r'/(?:index\.php/)?cate_newinfo/(\d+)\.html'),
            ('cwec.org.cn',r'/(?:index\.php/)?cate_newinfo/(\d+)\.html'))),
    # Public institutional forwarding lists are supplementary discovery, not
    # authoritative rules or company submission deadlines.
    Source('bucea','北京建筑大学科发院（转发）',FORWARD,
           'https://kfy.bucea.edu.cn/kjjlsb/zytz_a8c559f2f81642a98cf71cf8f177e585/index.htm',
           (('kfy.bucea.edu.cn',r'/kjjlsb/zytz_a8c559f2f81642a98cf71cf8f177e585/([a-f0-9]+)\.htm'),),
           extra_urls=('https://kfy.bucea.edu.cn/kjjlsb/zytz_a8c559f2f81642a98cf71cf8f177e585/index1.htm',
                       'https://kfy.bucea.edu.cn/kjjlsb/zytz_a8c559f2f81642a98cf71cf8f177e585/index3.htm')),
    Source('hhu','河海大学科技处（转发）',FORWARD,
           'https://kjc.hhu.edu.cn/tzgg_21391/list.htm',
           (('kjc.hhu.edu.cn',r'/(?:_t\d+/)?20\d{2}/\d{4}/c21391a(\d+)/page\.(?:htm|psp)'),)),
    Source('usts','苏州科技大学科技产业处（转发）',FORWARD,
           'https://kjcyc.usts.edu.cn/index/tzgg.htm',
           (('kjcyc.usts.edu.cn',r'/info/1046/(\d+)\.htm'),)),
)
BY_ID = {s.id: s for s in SOURCES}


def source_for(key):
    return BY_ID[key.split(':', 1)[0]]


EXCLUDE = re.compile(r'招标|竞争性磋商|竞争性谈判|采购公告|采购项目|成交公告|代理机构遴选|中标公告|门户网站临时下线')
RELEVANT = re.compile(r'申报|申请|项目|课题|研发|基金|科技奖励|科学技术奖|科技奖|获奖|提名|推荐|评选|表彰|人才|科技工作者|科技成果|技术成果|技术转移|创新券|共享券|揭榜|征集|创新平台')


def relevant(source, title):
    return source.include_all or (not EXCLUDE.search(title) and bool(RELEVANT.search(title)))


def category(title):
    if re.search(r'科技奖励|科学技术奖|科技奖|获奖|奖励目录|奖项|奖目录|技术发明奖|科技进步奖|自然科学奖|鲁班奖|詹天佑奖|工程奖|科技创新奖|工程建设标准科技创新奖|最高质量水平评价|优秀工程咨询成果', title):
        return '科技奖励'
    if re.search(r'人才|科技工作者|表彰|评选|青年科技|专家|荣誉', title):
        return '人才与荣誉'
    if re.search(r'公示|立项|评审|绩效|验收|结题|登记|备案|结果|名单', title):
        return '公示与管理'
    if re.search(r'申报|申请|项目|课题|研发|基金|揭榜|征集|指南', title):
        return '科研项目'
    return '其他通知'
