"""大模型调用：任何兼容 OpenAI 接口的服务都能用（DeepSeek、通义千问、豆包、Kimi 等）。"""
import json
import logging

from openai import OpenAI

from .config import settings

log = logging.getLogger(__name__)
_client = None


def client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key, timeout=60)
    return _client


def chat_json(system: str, user: str, default: dict | None = None) -> dict:
    """让模型返回 JSON。解析失败时返回 default，不让整个任务崩掉。"""
    try:
        resp = client().chat.completions.create(
            model=settings.llm_model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        text = resp.choices[0].message.content or "{}"
        return json.loads(text)
    except Exception as e:  # noqa: BLE001
        log.warning("LLM 调用失败: %s", e)
        return dict(default or {})
