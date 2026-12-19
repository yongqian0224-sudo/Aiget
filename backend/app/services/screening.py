"""两级筛选：先用规则粗筛（便宜），通过的再交给大模型精核（贵）。"""
import re

from ..llm import chat_json

# 表达需求的词：问价、问流程、找人
NEED_WORDS = [
    "多少钱", "怎么收费", "收费", "价格", "报价", "怎么办", "怎么弄", "怎么做", "流程", "需要什么",
    "找谁", "推荐", "靠谱", "联系", "电话", "微信", "私信", "能办", "可以办", "代办", "想办", "要办",
    "怎么报", "要不要", "需不需要", "能不能", "?", "？",
]
# 明显是同行或广告
SELLER_WORDS = ["我们公司", "我司", "专业代办", "需要的私我", "找我", "加我", "vx", "v信", "主页有", "低价代办", "欢迎咨询"]


def rough_pass(text: str) -> bool:
    t = (text or "").strip()
    if len(t) < 4 or len(t) > 300:
        return False
    low = t.lower()
    if any(w in low for w in SELLER_WORDS):
        return False
    return any(w in t for w in NEED_WORDS)


SYSTEM = """你在帮一家中小企业判断抖音评论区里的一条评论，是不是他们的潜在客户。
业务：{business}
目标客户：{customer_type}
可办理的业务模块：{modules}
目标城市：{regions}（以本人说的公司所在地或办理地为准；评论 IP 属地只作参考）
排除：{exclude}

请输出 JSON：
- is_self: 是否是本人有需求（不是替别人问、不是同行、不是闲聊）true/false
- is_current: 是否是近期要办 true/false
- module: 属于哪个业务模块，从可办理模块中选一个；判断不了填 "待确认"
- city: 本人提到的城市；没提就根据 IP 属地猜，并在 reason 里说明；完全不知道填 ""
- city_match: 是否在目标城市内，或不能排除 true/false
- score: 0-100 意向分。本人在问价格/流程/找人且城市匹配，80 以上
- reason: 一句话推荐理由，引用原话中的关键信息
只输出 JSON。"""


def judge(persona, quote: str, ip_location: str, source_title: str) -> dict:
    sys = SYSTEM.format(
        business=persona.business, customer_type=persona.customer_type,
        modules="、".join(persona.modules) or "不限", regions="、".join(persona.regions) or "不限",
        exclude=persona.exclude,
    )
    user = f"视频标题：{source_title}\n评论 IP 属地：{ip_location}\n评论原话：{quote}"
    d = chat_json(sys, user, default={"score": 0})
    score = int(d.get("score", 0) or 0)
    if not d.get("is_self") or not d.get("city_match", True):
        score = min(score, 40)
    if not d.get("is_current", True):
        score = min(score, 60)
    return {
        "score": max(0, min(100, score)),
        "module": str(d.get("module", "待确认"))[:50],
        "city": str(d.get("city", ""))[:50],
        "reason": str(d.get("reason", ""))[:300],
    }


PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
WECHAT_RE = re.compile(r"(?:微信|vx|VX|v信|wx|WX)[号:：\s]*([a-zA-Z][-_a-zA-Z0-9]{5,19})")


def extract_contact(text: str) -> str:
    """从客户回复里提取手机号或微信号。"""
    m = PHONE_RE.search(text or "")
    if m:
        return m.group(0)
    m = WECHAT_RE.search(text or "")
    if m:
        return "微信 " + m.group(1)
    return ""
