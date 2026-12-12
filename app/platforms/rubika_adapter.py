"""
rubika_adapter.py — Rubika platform adapter for Robika Smart Helpdesk Bot.

WHY A PLATFORM ADAPTER
----------------------
The Rubika Bot API (via rubpy) is used to:
  * receive group/private messages
  * send replies with inline keyboards
  * handle callbacks
  * manage groups (locks, bans, mutes)

This adapter wraps rubpy so the rest of the bot stays platform-agnostic.
If rubpy is not installed, minimal stubs are installed so imports still work
and the business logic can be tested without a Rubika token.
"""
from __future__ import annotations

import logging
import sys
import types
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger("helpdesk-bot")

# ── rubpy stub installation (fallback when rubpy is not installed) ────────
try:
    import rubpy  # type: ignore
    _RUBIKA_AVAILABLE = True
    logger.info("rubpy detected — real Rubika adapter active")
except ImportError:  # pragma: no cover - rubpy not installed
    _RUBIKA_AVAILABLE = False
    logger.warning("rubpy not installed — using stubs (tests only)")


class _Anything:
    """Object that tolerates any attribute access / call / operator."""
    def __getattr__(self, name):
        return _Anything()
    def __call__(self, *a, **k):
        return _Anything()
    def __eq__(self, other):
        return _Anything()
    def __and__(self, other): return _Anything()
    def __or__(self, other): return _Anything()
    def __invert__(self): return _Anything()
    def __contains__(self, item): return True
    def __len__(self): return 0
    def __iter__(self): return iter([])


class _StubBot:
    """Stub Rubika bot for environments without rubpy."""
    def __init__(self, *a, **k):
        pass
    async def __aenter__(self):
        return self
    async def __aexit__(self, *a):
        return False
    def on(self, *a, **k):
        def deco(fn):
            return fn
        return deco
    async def send_message(self, *a, **k):
        return _Anything()
    async def answer_callback_query(self, *a, **k):
        return _Anything()
    async def edit_message_text(self, *a, **k):
        return _Anything()
    async def ban_chat_member(self, *a, **k):
        return _Anything()
    async def mute_chat_member(self, *a, **k):
        return _Anything()
    async def pin_message(self, *a, **k):
        return _Anything()


class RubikaAdapter:
    """
    Platform-agnostic Rubika adapter.

    Methods are async. All Rubika-specific logic lives here so the
    business handlers never import rubpy directly.
    """

    def __init__(self, token: str | None = None, secret: str | None = None):
        self.token = token
        self.secret = secret
        self._handlers: dict[str, list[Callable]] = {}
        self._bot: Any = None

        if not _RUBIKA_AVAILABLE:
            self._bot = _StubBot()
        else:
            self._bot = self._create_real_bot()

    def _create_real_bot(self) -> Any:
        """Create a real rubpy Bot instance."""
        # rubpy Bot constructor varies by version; we keep it flexible.
        from rubpy import BotClient  # type: ignore
        return BotClient(token=self.token)

    # ── handler registration ─────────────────────────────────────────────
    def on_message(self, handler: Callable) -> None:
        self._handlers.setdefault("message", []).append(handler)

    def on_callback(self, handler: Callable) -> None:
        self._handlers.setdefault("callback", []).append(handler)

    def on_command(self, command: str, handler: Callable) -> None:
        self._handlers.setdefault(f"cmd:{command}", []).append(handler)

    # ── sending ──────────────────────────────────────────────────────────
    async def send_message(self, object_guid: str, text: str,
                           keyboard: list[list[dict]] | None = None,
                           parse_mode: str = "Markdown") -> Any:
        """Send a text message, optionally with an inline keyboard."""
        payload = {"object_guid": object_guid, "text": text}
        if keyboard:
            payload["keyboard"] = keyboard
        return await self._bot.send_message(**payload)

    async def answer_callback(self, callback_id: str, text: str = "",
                              show_alert: bool = False) -> Any:
        return await self._bot.answer_callback_query(callback_id, text, show_alert)

    async def edit_message(self, message_id: str, object_guid: str,
                           text: str, keyboard: list[list[dict]] | None = None) -> Any:
        return await self._bot.edit_message_text(message_id, object_guid, text, keyboard)

    # ── group moderation ─────────────────────────────────────────────────
    async def ban_member(self, object_guid: str, user_guid: str) -> Any:
        return await self._bot.ban_chat_member(object_guid, user_guid)

    async def mute_member(self, object_guid: str, user_guid: str,
                          until_date: int | None = None) -> Any:
        return await self._bot.mute_chat_member(object_guid, user_guid, until_date)

    async def pin(self, object_guid: str, message_id: str) -> Any:
        return await self._bot.pin_message(object_guid, message_id)

    # ── running ──────────────────────────────────────────────────────────
    async def run_forever(self) -> None:
        """Start the bot event loop (blocks)."""
        if _RUBIKA_AVAILABLE:
            await self._bot.run()
        else:
            logger.info("Rubika adapter running in stub mode (no real connection)")
            # Stub: keep event loop alive but do nothing
            import asyncio
            while True:
                await asyncio.sleep(3600)

    def is_available(self) -> bool:
        return _RUBIKA_AVAILABLE
