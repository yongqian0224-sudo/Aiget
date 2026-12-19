"""把用户一句话的生意描述变成客户画像和抖音搜索词。"""
from ..llm import chat_json

SYSTEM = """你是中国中小企业的获客顾问。用户会用一句话描述自己的生意。
请输出 JSON，字段：
- business: 用户做的业务，一句话
- customer_type: 目标客户是谁，一句话
- regions: 目标客户所在城市数组；用户没说城市就用空数组
- modules: 用户能提供的具体业务模块数组（例如 公司注册、代理记账报税、公司注销、个体户零申报、工商年报）
- exclude: 需要排除的人（同行、广告号、外地客户等），一句话
- keywords: 6 到 10 个抖音搜索词。每个词都要带上城市（如有）和具体需求，例如「杭州公司注册代办」「杭州新公司记账多少钱」。
  选那些"有需求的人会在评论区提问"的视频类型的搜索词。
- missing: 如果缺少关键信息（城市、业务范围），给出一个要追问用户的问题，否则为空字符串
只输出 JSON。"""


def build_persona(text: str) -> dict:
    data = chat_json(SYSTEM, text, default={})
    return {
        "business": str(data.get("business", ""))[:200],
        "customer_type": str(data.get("customer_type", ""))[:300],
        "regions": [str(x) for x in data.get("regions", [])][:5],
        "modules": [str(x) for x in data.get("modules", [])][:8],
        "exclude": str(data.get("exclude", "同行、广告号"))[:300],
        "keywords": [str(x) for x in data.get("keywords", [])][:10],
        "missing": str(data.get("missing", "")),
    }
