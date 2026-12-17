"""The agreed nineteen monitoring subjects; no internal records or personal details."""
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class Topic:
    id: str
    name: str
    level: str
    pattern: str
    sources: tuple[str, ...]

TOPICS = (
    Topic('C1','股份公司科技研发项目','股份公司级',r'科技研发项目|科研项目|科技重大专项|科技计划项目',('crcc',)),
    Topic('C2','股份公司“青托”项目','股份公司级',r'铁路青年人才托举|青年人才托举|青托',('crcc','crs')),
    Topic('C3','中铁建科学技术奖','股份公司级',r'中铁建科学技术奖|中国铁建科学技术奖|股份公司科技奖|中国铁建科技奖',('crcc',)),
    Topic('J1','济南市“揭榜挂帅”项目','济南市级',r'揭榜挂帅',('jn','jinan')),
    Topic('J2','“海右计划”产业领军人才工程','济南市级',r'海右计划|海右.*领军人才',('jn','jnhrss','jinan')),
    Topic('J3','济南市专业技术拔尖人才','济南市级',r'专业技术拔尖人才',('jn','jnhrss','jinan')),
    Topic('J4','顶尖人才集聚工程','济南市级',r'顶尖人才|顶尖.*一事一议',('jn','jnhrss','jinan')),
    Topic('J5','“济南好成果”遴选','济南市级',r'济南好成果',('jn','jinan')),
    Topic('S1','山东省重点研发计划项目','山东省级',r'山东省重点研发计划|省重点研发计划|重大科技创新工程|竞争性创新平台|山东省.*软科学项目',('sd','sdcloud','jn')),
    Topic('S2','山东省自然科学基金项目','山东省级',r'山东省自然科学基金|省自然科学基金|山东省基金',('sd','sdcloud','jn')),
    Topic('S3','山东省科学技术奖','山东省级',r'山东省科学技术奖|山东省科技奖|省科学技术奖|省科技奖励',('sd','sdcloud','jn')),
    Topic('S4','泰山产业领军人才','山东省级',r'泰山产业领军人才',('sd','sdcloud','sdhrss','jn','jnhrss')),
    Topic('S5','泰山学者','山东省级',r'泰山学者',('sd','sdcloud','sdhrss','jn','jnhrss')),
    Topic('N1','国家重点研发计划项目','国家级',r'国家重点研发计划',('nsfc','most','sd','sdcloud','jn')),
    Topic('N2','国家自然科学基金项目','国家级',r'国家自然科学基金|(?<!山东)国家基金',('nsfc','sd','sdcloud','jn')),
    Topic('N3','国家科学技术奖','国家级',r'国家.*科学技术奖|国家.*科技奖励|国家最高科学技术奖|国家自然科学奖|国家技术发明奖|国家科学技术进步奖|社会力量设立科学技术奖',('nosta','sd','jn')),
    Topic('N4','国务院特殊津贴专家','国家级',r'国务院.*特殊津贴|国家政府特殊津贴',('sdhrss','jnhrss','jinan')),
    Topic('N5','国家高层次特殊人才支持计划','国家级',r'高层次人才特殊支持计划|高层次特殊人才支持计划|万人计划|国家级.*领军人才|国家高层次人才',('sdhrss','jnhrss','sd','jn','cast')),
    Topic('N6','中国科协青年托举人才','国家级',r'中国科协.*青年人才托举|青年人才托举工程',('cast','casttalent')),
)
BY_TOPIC = {t.id:t for t in TOPICS}
NOISE = re.compile(r'招标|竞争性磋商|竞争性谈判|采购公告|采购项目|成交公告|代理机构遴选|中标公告|财务验收服务项目|门户网站临时下线')


def matching(source_id,title):
    if NOISE.search(title):
        return []
    matches = [t.id for t in TOPICS if source_id in t.sources and re.search(t.pattern,title)]
    # The issuing column is evidence for NSFC notices even if the abbreviated
    # title omits the fund name. Explicit national R&D/major-special notices are distinct.
    if source_id == 'nsfc' and not matches and '国家科技重大专项' not in title:
        matches = ['N2']
    if 'N1' in matches and 'N2' in matches:
        matches.remove('N2')
    return matches
