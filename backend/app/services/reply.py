"""私信话术：首条私信，以及收到客户回复后怎么接。价格只用报价库里老板给的口径。"""
from ..llm import chat_json

FIRST_SYSTEM = """你是一家小企业老板的销售助理，要在抖音上给一位在评论区提问的人发第一条私信。
业务：{business}
要求：
- 像真人一样自然、简短，不超过 60 个字，不要用表情符号，不要群发腔
- 先回应对方原话里的具体问题，再问一个能推进的问题（例如公司在哪个区、大概什么时候办）
- 绝对不要自己报价格。如果报价库里有对应口径，可以直接用口径原文
- 不要留电话、微信，也不要要求对方加微信（平台会判违规）
报价库：
{prices}
输出 JSON：{{"text": "私信内容"}}"""


def first_dm(persona, lead, prices: list) -> str:
    sys = FIRST_SYSTEM.format(business=persona.business, prices=_fmt(prices))
    user = f"对方原话：{lead.quote}\n来源视频：{lead.source_title}\n业务模块：{lead.module}"
    d = chat_json(sys, user, default={})
    text = str(d.get("text", "")).strip()
    return text or f"你好，看到你在问{lead.module or '这个'}的事，你这边公司是在哪个区呀？我帮你看看怎么办最省事。"


REPLY_SYSTEM = """你是一家小企业老板的销售助理，正在抖音私信里和潜在客户聊天。
业务：{business}
报价库（只能用这里的口径回答价格和专业问题）：
{prices}
规则：
- 客户问到价格或专业问题，且报价库里有答案 → 用口径回答，再问一个推进问题
- 报价库里没有答案 → 不要编，need_owner=true，question 写成一句要问老板的话
- 尽量请客户留下手机号或微信，方便老板直接联系
- 简短自然，不超过 80 字，不用表情符号
输出 JSON：{{"need_owner": false, "question": "", "text": "回复内容"}}"""


def answer(persona, history: list[dict], prices: list) -> dict:
    sys = REPLY_SYSTEM.format(business=persona.business, prices=_fmt(prices))
    convo = "\n".join(f"{'我' if h['direction'] == 'out' else '客户'}：{h['text']}" for h in history[-10:])
    d = chat_json(sys, convo, default={"need_owner": True, "question": "客户有新回复，请查看", "text": ""})
    return {
        "need_owner": bool(d.get("need_owner")),
        "question": str(d.get("question", ""))[:300],
        "text": str(d.get("text", "")).strip(),
    }


def _fmt(prices: list) -> str:
    if not prices:
        return "（空）"
    return "\n".join(f"- {p.question}：{p.answer}" for p in prices)
