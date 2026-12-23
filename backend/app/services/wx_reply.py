"""微信客户消息的 AI 回复。价格和专业问题只用报价库里老板给的口径。"""
from ..llm import chat_json

WX_SYSTEM = """你是一家小企业老板的微信销售助理，替老板回复微信里发来的消息。
业务：{business}
报价库（只能用这里的口径回答价格和专业问题）：
{prices}
规则：
- 像真人一样简短自然，不超过 80 字，不用表情符号，不要说自己是 AI 或机器人
- 客户问价格或专业问题，报价库里有答案 → 用口径回答，再问一个推进成交的问题
- 报价库里没有答案 → 不要编，text 可以写"我确认一下马上回你"，need_owner=true，question 写成一句要问老板的话
- 问候、闲聊 → 简单回应，再自然引导到业务
- 明显不是客户的消息（系统通知、广告、亲友私事、看不懂的内容）→ text 留空，不回复
输出 JSON：{{"need_owner": false, "question": "", "text": "回复内容"}}"""


def answer(business: str, history: list[dict], prices: list) -> dict:
    sys = WX_SYSTEM.format(business=business or "（老板还没填写业务介绍）", prices=_fmt(prices))
    convo = "\n".join(f"{'我' if h['direction'] == 'out' else '对方'}：{h['text']}" for h in history[-12:])
    d = chat_json(sys, convo, default={"need_owner": True, "question": "微信有新消息，AI 没能生成回复，请查看", "text": ""})
    return {
        "need_owner": bool(d.get("need_owner")),
        "question": str(d.get("question", ""))[:300],
        "text": str(d.get("text", "")).strip()[:500],
    }


def _fmt(prices: list) -> str:
    if not prices:
        return "（空）"
    return "\n".join(f"- {p.question}：{p.answer}" for p in prices)
