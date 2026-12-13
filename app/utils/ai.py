"""
ai.py — AI integration module for Robika University Bot.

Supports OpenRouter (default) and local model providers.
Used for:
- Answering questions not covered by FAQ
- Summarizing long answers
- Generating example responses for custom commands
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any

import urllib.request

logger = logging.getLogger("helpdesk-bot")


class AIClient:
    """Simple AI client that calls a compatible chat-completions API."""

    def __init__(self, provider: str = "openrouter",
                 api_key: str = "", model: str = "gemma-3-27b-it"):
        self.provider = provider
        self.api_key = api_key
        self.model = model
        self.base_url = (
            "https://openrouter.ai/api/v1" if provider == "openrouter"
            else os.getenv("AI_BASE_URL", "http://localhost:11434/v1")
        )

    async def complete(self, messages: list[dict[str, str]],
                       temperature: float = 0.3,
                       max_tokens: int = 800) -> str:
        """Return AI completion text or an error message."""
        if not self.api_key:
            return "⚠️ کلید API هوش مصنوعی تنظیم نشده است."

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
                "HTTP-Referer": "https://github.com/XWORAZMI/robika-university-bot",
                "X-Title": "Robika Smart Helpdesk Rubika",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode("utf-8"))
            return result["choices"][0]["message"]["content"].strip()
        except Exception as e:
            logger.exception("AI completion failed")
            return f"❌ خطا در پاسخ هوش مصنوعی: {e}"

    async def answer_question(self, question: str,
                              context: str | None = None) -> str:
        """Answer a user question using FAQ context if provided."""
        system = (
            "شما یک دستیار هوشمند برای پاسخ به سوالات اداری و حقوقی دانشگاه هستید. "
            "پاسخ‌ها را کوتاه، فارسی و دقیق بدهید. اگر اطلاعات کافی ندارید، بگویید که نمی‌توانید پاسخ دهید."
        )
        user_content = question
        if context:
            user_content = (f"متن مرجع:\n{context}\n\n"
               f"سوال: {question}")
        return await self.complete([
            {"role": "system", "content": system},
            {"role": "user", "content": user_content},
        ])

    async def summarize(self, text: str) -> str:
        return await self.complete([
            {"role": "system", "content": "متن زیر را به فارسی و در حداکثر ۳ خط خلاصه کنید:"},
            {"role": "user", "content": text},
        ])
