"""Original nineteen subjects plus national engineering award fields."""
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class Topic:
    id: str
    name: str
    level: str
    pattern: str
    sources: tuple[str, ...]

ORIGINAL_TOPICS = (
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
# The engineering topics deliberately use award names, not just "technology"
# or "project", so that unrelated conference and research notices are not collected.
ENGINEERING_LEVEL = '行业奖项'
FORWARDERS = ('bucea','hhu','usts')
ENGINEERING_TOPICS = (
    Topic('E1','铁路与城市轨道交通',ENGINEERING_LEVEL,
          r'中国铁道学会.{0,12}(?:科学技术奖|科技奖|科技进步奖)|詹天佑铁道科学技术奖|茅以升.{0,8}铁道工程师奖|城市轨道交通.{0,12}(?:科技进步奖|科学技术奖|科技奖)|铁路优质工程',
          ('crs','camet','cctaw')+FORWARDERS),
    Topic('E2','公路、桥梁与综合交通',ENGINEERING_LEVEL,
          r'中国公路学会.{0,12}(?:科学技术奖|科技奖|科技进步奖)|中国交通运输协会.{0,12}(?:科学技术奖|科技奖)|中国智能交通协会.{0,12}(?:科学技术奖|科技奖)|公路交通.{0,8}(?:科技奖|科技进步奖)|桥梁.{0,6}(?:科学技术奖|科技奖)|中国航海学会.{0,12}(?:科学技术|科技|技术发明|创新).{0,4}奖',
          ('chts','cctaw','its')+FORWARDERS),
    Topic('E3','土木、建筑与钢结构',ENGINEERING_LEVEL,
          r'中国土木工程(?:学会.{0,12}(?:科学技术奖|科技奖)|詹天佑奖)|中国建筑学会.{0,12}(?:科技进步奖|科学技术奖|建筑设计奖|科技奖)|中国钢结构协会.{0,12}(?:科学技术奖|科技奖|科技进步奖|科学技术进步奖)|梁思成建筑奖|钢结构大师',
          ('cces','asc','cncscs')+FORWARDERS),
    Topic('E4','工程建设、质量与勘察设计',ENGINEERING_LEVEL,
          r'工程建设科学技术奖|工程建设标准科技创新奖|华夏建设科学技术奖|鲁班奖|国家优质工程奖|全国优秀工程勘察设计|工程勘察设计行业.{0,12}(?:奖|评优)|中国勘察设计协会.{0,12}(?:科学技术奖|科技奖)|优秀工程咨询成果奖|中国建筑业协会.{0,8}(?:科技奖|科学技术奖)',
          ('cacem','zgjzy','chinaeda','cwec')+FORWARDERS),
    Topic('E5','岩土、隧道与地质工程',ENGINEERING_LEVEL,
          r'中国岩石力学与工程学会.{0,12}(?:科学技术奖|科技进步奖|科技奖)|岩土.{0,6}(?:科学技术奖|科技奖)|隧道.{0,6}(?:科学技术奖|科技奖)|中国地质学会.{0,12}(?:科学技术奖|科技奖)|黄汲清青年地质科学技术奖',
          ('csrme',)+FORWARDERS),
    Topic('E6','水利、水电与大坝工程',ENGINEERING_LEVEL,
          r'大禹水利科学技术奖|水力发电科学技术奖|水利水电工程优质.{0,5}大禹.{0,3}奖|中国水资源战略研究会.{0,8}科学技术奖|中国大坝工程学会.{0,8}科学技术奖|潘家铮奖|水电青年科技奖',
          ('cwec',)+FORWARDERS),
    Topic('E7','测绘与地理信息',ENGINEERING_LEVEL,
          r'测绘(?:地理信息)?科学技术奖|测绘(?:科技进步奖|科技奖)|优秀测绘工程奖|地理信息(?:科学技术奖|科技进步奖|科技奖|优秀工程奖)',
          ('csgpc',)+FORWARDERS),
    Topic('E8','建筑材料、材料与冶金',ENGINEERING_LEVEL,
          r'建筑材料科学技术奖|建材科技奖|冶金科学技术奖|有色金属工业科学技术奖|中国材料研究学会.{0,8}(?:科学技术奖|科技奖)|材料科学技术奖',
          ('cbmf','csm')+FORWARDERS),
    Topic('E9','机械、电力与电气工程',ENGINEERING_LEVEL,
          r'机械工业科学技术奖|中国机械工程学会.{0,10}(?:科学技术奖|科技奖)|电力科学技术奖|中国电机工程学会.{0,10}(?:科学技术奖|科技奖)|中国电工技术学会.{0,10}(?:科学技术奖|科技奖)',
          ('cmes','csee','ces')+FORWARDERS),
    Topic('E10','电子、通信与数字工程',ENGINEERING_LEVEL,
          r'中国电子学会.{0,8}(?:科学技术奖|科技奖)|中国通信学会.{0,8}(?:科学技术奖|科技奖)|麒麟科学技术奖|中国计算机学会.{0,8}(?:科学技术奖|科技奖)|中国自动化学会.{0,8}(?:科学技术奖|科技奖)|中国人工智能学会.{0,8}(?:科学技术奖|科技奖)',
          ('cie','cic')+FORWARDERS),
    Topic('E11','市政与生态环境工程',ENGINEERING_LEVEL,
          r'环境保护科学技术奖|中国环境科学学会.{0,8}(?:科学技术奖|科技奖)|中国市政工程协会.{0,8}(?:科学技术奖|科技奖)|市政工程最高质量水平评价|市政.{0,5}科技(?:奖|进步奖)|中国城镇供水排水协会.{0,8}(?:科技奖|科学技术奖)',
          ('zgsz','cses')+FORWARDERS),
    Topic('E12','化工及其他工程科技奖励',ENGINEERING_LEVEL,
          r'中国化工学会.{0,8}(?:科学技术奖|科技奖)|侯德榜化工科学技术奖|中国石油和化学工业联合会.{0,8}科学技术奖|中国安全生产协会.{0,8}(?:科学技术奖|科技奖)|中国职业安全健康协会.{0,8}(?:科学技术奖|科技奖)|杰出工程师奖|光华工程科技奖|茅以升科学技术奖|中国产学研合作促进会.{0,8}科技创新奖',
          ('ciesc','cctaw','crs')+FORWARDERS),
)
TOPICS = ORIGINAL_TOPICS + ENGINEERING_TOPICS
# Award-stage classification is independent of whether a notice is currently open.
# A result/policy containing the word "申报" is NOT an active call.
RESULT = re.compile(r'公示|拟授|获奖|授奖|奖励结果|评审结果|表彰|颁发|获选|形式审查|受理情况|受理项目')
RULE = re.compile(r'奖励办法|评选办法|实施细则|管理办法|评审规则|政策解读|章程|评选管理规定|奖励制度')
CALL = re.compile(r'申报|提名|推荐|征集|评选活动|评选工作|报送|延长.{0,8}截止|受理.{0,8}(?:奖|申报)')
NO_CALL = re.compile(r'培训|讲座|经验交流|评审会|表彰大会|专家库|专家入库|专家征集|专家推荐|获奖成果推介|成果展示|获奖项目[:：]|获奖项目[：:]|一等奖项目[：:]|二等奖项目[：:]')
def award_stage(title):
    if RESULT.search(title):
        return '结果/公示'
    if RULE.search(title):
        return '规则/其他'
    if CALL.search(title) and not NO_CALL.search(title):
        return '申报/提名'
    return '规则/其他'

BY_TOPIC = {t.id:t for t in TOPICS}
NOISE = re.compile(r'招标|竞争性磋商|竞争性谈判|采购公告|采购项目|成交公告|代理机构遴选|中标公告|财务验收服务项目|门户网站临时下线')


def matching(source_id,title):
    if NOISE.search(title):
        return []
    matches = [t.id for t in TOPICS if source_id in t.sources and re.search(t.pattern,title)]
    # In the engineering section exclude award-adjacent training, case studies
    # and recruitment. Preserve the original 19-topic matching behavior.
    if NO_CALL.search(title):
        matches = [t for t in matches if not t.startswith('E')]
    if re.search(r'征求意见|意见征集',title):
        matches = [t for t in matches if not t.startswith('E') or RULE.search(title)]
    # The issuing column is evidence for NSFC notices even if the abbreviated
    # title omits the fund name. Explicit national R&D/major-special notices are distinct.
    if source_id == 'nsfc' and not matches and '国家科技重大专项' not in title:
        matches = ['N2']
    if 'N1' in matches and 'N2' in matches:
        matches.remove('N2')
    return matches
