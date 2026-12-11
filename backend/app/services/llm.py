"""LLM 网关骨架。

当前只提供接口与开发期占位返回；接入 DeepSeek 时在这里实现
OpenAI 兼容的 /chat/completions 调用，并按 usage 记录 tokens。
"""

import json
from collections.abc import AsyncGenerator
from typing import Any

import httpx

from app.core.config import settings


class LLMClient:
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key if api_key is not None else settings.llm_api_key
        self.model = model or settings.llm_model
        self.base_url = settings.llm_base_url.rstrip("/")

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    async def complete(
        self,
        messages: list[dict],
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> dict:
        """返回 {text, tokens_in, tokens_out, cached_tokens, cost_usd}。

        未配置密钥时返回开发占位内容，不发起网络请求。
        """

        if not self.configured:
            return {
                "text": "",
                "tokens_in": 0,
                "tokens_out": 0,
                "cached_tokens": 0,
                "cost_usd": 0,
                "configured": False,
            }

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens or settings.chat_max_tokens,
            "temperature": 0,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()

        usage = data.get("usage", {})
        content = (data.get("choices") or [{}])[0].get("message", {}).get(
            "content"
        )
        return {
            "text": content or "",
            "tokens_in": usage.get("prompt_tokens", 0),
            "tokens_out": usage.get("completion_tokens", 0),
            "cached_tokens": usage.get("prompt_cache_hit_tokens", 0),
            "cost_usd": 0,
            "configured": True,
        }

    async def stream_complete(
        self,
        messages: list[dict],
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> AsyncGenerator[dict[str, Any], None]:
        """流式返回：{"type":"delta","text":...} 或 {"type":"usage",...}。"""

        if not self.configured:
            yield {
                "type": "usage",
                "usage": {
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "cached_tokens": 0,
                    "cost_usd": 0,
                    "configured": False,
                },
            }
            return

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens or settings.chat_max_tokens,
            "temperature": 0,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {"Authorization": f"Bearer {self.api_key}"}
        usage: dict[str, Any] | None = None

        async with httpx.AsyncClient(timeout=90) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        continue

                    if chunk.get("usage"):
                        raw = chunk["usage"]
                        usage = {
                            "tokens_in": raw.get("prompt_tokens", 0),
                            "tokens_out": raw.get("completion_tokens", 0),
                            "cached_tokens": raw.get("prompt_cache_hit_tokens", 0),
                            "cost_usd": 0,
                            "configured": True,
                        }

                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    text = delta.get("content")
                    if text:
                        yield {"type": "delta", "text": text}

        yield {
            "type": "usage",
            "usage": usage
            or {
                "tokens_in": 0,
                "tokens_out": 0,
                "cached_tokens": 0,
                "cost_usd": 0,
                "configured": True,
            },
        }


llm_client = LLMClient()
