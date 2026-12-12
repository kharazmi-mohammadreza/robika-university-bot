"""
middleware.py — Rate limiting, anti-flood, anti-spam, and group-lock middleware.

Rubika edition — works with any platform adapter.
"""
from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from typing import Any

from app.config import settings


class RateLimiter:
    """Sliding-window per-user rate limiter (per-minute)."""

    def __init__(self, limit_per_minute: int | None = None):
        self.limit = limit_per_minute or settings.rate_limit_per_minute
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def allow(self, key: str) -> bool:
        now = time.monotonic()
        async with self._lock:
            q = self._hits[key]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


class FloodLimiter:
    """Per-second message limiter per user (anti-flood)."""

    def __init__(self, limit_per_second: int | None = None):
        self.limit = limit_per_second or settings.flood_limit_per_second
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def allow(self, key: str) -> bool:
        now = time.monotonic()
        async with self._lock:
            q = self._hits[key]
            while q and now - q[0] > 1:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


class GroupLockManager:
    """Checks group-level locks before processing a message."""

    def __init__(self, db: Any):
        self.db = db

    async def is_locked(self, group_id: str, lock_name: str) -> bool:
        locks = await self.db.get_locks(group_id)
        return locks.get(f"lock_{lock_name}", False)

    async def should_block(self, group_id: str, message_type: str) -> str | None:
        """Return a block reason string if the message type is locked, else None."""
        if message_type == "forward" and await self.is_locked(group_id, "forward"):
            return "فوروارد قفل است."
        if message_type == "link" and await self.is_locked(group_id, "link"):
            return "لینک قفل است."
        if message_type == "mention" and await self.is_locked(group_id, "mention"):
            return "منشن قفل است."
        if message_type == "photo" and await self.is_locked(group_id, "photo"):
            return "تصویر قفل است."
        if message_type == "video" and await self.is_locked(group_id, "video"):
            return "ویدیو قفل است."
        if message_type == "file" and await self.is_locked(group_id, "file"):
            return "فایل قفل است."
        if message_type == "sticker" and await self.is_locked(group_id, "sticker"):
            return "استیکر قفل است."
        if message_type == "gif" and await self.is_locked(group_id, "gif"):
            return "گیف قفل است."
        if message_type == "voice" and await self.is_locked(group_id, "voice"):
            return "پیام صوتی قفل است."
            return "پیام صوتی قفل است."
        if message_type == "contact" and await self.is_locked(group_id, "contact"):
            return "مخاطب قفل است."
        if message_type == "location" and await self.is_locked(group_id, "location"):
            return "موقعیت جغرافیایی قفل است."
        if message_type == "bot" and await self.is_locked(group_id, "bot"):
            return "ربات قفل است."
        if message_type == "game" and await self.is_locked(group_id, "game"):
            return "بازی قفل است."
        if message_type == "poll" and await self.is_locked(group_id, "poll"):
            return "نظرسنجی قفل است."
        if message_type == "inline" and await self.is_locked(group_id, "inline"):
            return "اینلاین قفل است."
        return None


# Global singletons
rate_limiter = RateLimiter()
flood_limiter = FloodLimiter()
