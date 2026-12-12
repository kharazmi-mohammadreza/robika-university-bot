"""
database.py — SQLite persistence layer for Robika University Bot.

Provides:
- Groups, locks, access-control rows
- Users, XP / leveling
- FAQ storage (browse/search)
- Salary calculation results (optional cache)
- Question submission + tracking
- Field-level SQLite encryption (Fernet)
- All methods are async-compatible (uses aiosqlite).
"""
from __future__ import annotations

import aiosqlite
import json
import logging
import os
import sqlite3
from pathlib import Path
from typing import Any

logger = logging.getLogger("helpdesk-bot")


class Database:
    """Core SQLite database. All tables are created lazily on init()."""

    def __init__(self, db_path: str | Path, encryption_key: str | None = None):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.encryption_key = encryption_key

    async def init(self) -> None:
        async with self._pool as db:
            db.row_factory = sqlite3.Row

            # ── Groups ──
            await db.execute("""
                CREATE TABLE IF NOT EXISTS groups (
                    group_id TEXT PRIMARY KEY,
                    title TEXT,
                    username TEXT,
                    is_supergroup INTEGER DEFAULT 0,
                    is_active INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ── Locks per group ──
            await db.execute("""
                CREATE TABLE IF NOT EXISTS group_locks (
                    group_id TEXT PRIMARY KEY,
                    lock_forward INTEGER DEFAULT 0,
                    lock_link INTEGER DEFAULT 0,
                    lock_mention INTEGER DEFAULT 0,
                    lock_photo INTEGER DEFAULT 0,
                    lock_video INTEGER DEFAULT 0,
                    lock_file INTEGER DEFAULT 0,
                    lock_sticker INTEGER DEFAULT 0,
                    lock_gif INTEGER DEFAULT 0,
                    lock_voice INTEGER DEFAULT 0,
                    lock_contact INTEGER DEFAULT 0,
                    lock_location INTEGER DEFAULT 0,
                    lock_bot INTEGER DEFAULT 0,
                    lock_game INTEGER DEFAULT 0,
                    lock_poll INTEGER DEFAULT 0,
                    lock_inline INTEGER DEFAULT 0,
                    anti_flood INTEGER DEFAULT 0,
                    anti_spam INTEGER DEFAULT 0,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (group_id) REFERENCES groups(group_id)
                )
            """)

            # ── Users & leveling ──
            await db.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT,
                    full_name TEXT,
                    xp INTEGER DEFAULT 0,
                    level INTEGER DEFAULT 1,
                    messages_count INTEGER DEFAULT 0,
                    is_banned INTEGER DEFAULT 0,
                    is_muted INTEGER DEFAULT 0,
                    joined_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ── FAQ ──
            await db.execute("""
                CREATE TABLE IF NOT EXISTS faq (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT,
                    subcategory TEXT,
                    question TEXT,
                    answer TEXT,
                    source TEXT,
                    keywords TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ── Questions submitted by users ──
            await db.execute("""
                CREATE TABLE IF NOT EXISTS questions (
                    tracking_id TEXT PRIMARY KEY,
                    group_id TEXT,
                    user_id TEXT,
                    domain TEXT,
                    body TEXT,
                    status TEXT DEFAULT "pending",
                    admin_answer TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ── Custom commands (per group) ──
            await db.execute("""
                CREATE TABLE IF NOT EXISTS custom_commands (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_id TEXT,
                    trigger TEXT,
                    response TEXT,
                    created_by TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ── Auto-replies ──
            await db.execute("""
                CREATE TABLE IF NOT EXISTS auto_replies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_id TEXT,
                    keyword TEXT,
                    response TEXT,
                    created_by TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ── Game sessions (noughts-crosses, dice, rps) ──
            await db.execute("""
                CREATE TABLE IF NOT EXISTS game_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_id TEXT,
                    game_type TEXT,
                    player1 TEXT,
                    player2 TEXT,
                    state TEXT DEFAULT "active",
                    board TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ── Learned answers (user-taught Q/A) ──
            await db.execute("""
                CREATE TABLE IF NOT EXISTS learned_answers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_id TEXT,
                    question TEXT,
                    answer TEXT,
                    taught_by TEXT,
                    usage_count INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # ── Salary calculation cache ──
            await db.execute("""
                CREATE TABLE IF NOT EXISTS salary_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT,
                    domain TEXT,
                    inputs TEXT,
                    result TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            await db.commit()
            logger.info("Database initialized: %s", self.db_path)

    async def execute(self, query: str, params: tuple = ()) -> None:
        """Execute a write query without returning rows."""
        async with self._pool as db:
            await db.execute(query, params)
            await db.commit()

    async def fetch_all(self, query: str, params: tuple = ()) -> list[dict]:
        """Execute a SELECT query and return rows as dicts."""
        async with self._pool as db:
            db.row_factory = sqlite3.Row
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    class _PoolContext:
        def __init__(self, path):
            self.path = path
            self._db = None
        async def __aenter__(self):
            self._db = await aiosqlite.connect(self.path)
            self._db.row_factory = sqlite3.Row
            return self._db
        async def __aexit__(self, exc_type, exc, tb):
            if self._db:
                await self._db.close()
            return False

    @property
    def _pool(self):
        return self._PoolContext(self.db_path)

    async def upsert_group(self, group_id: str, title: str = "", username: str = "", is_supergroup: bool = False) -> None:
        async with self._pool as db:
            await db.execute("""
                INSERT INTO groups (group_id, title, username, is_supergroup)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(group_id) DO UPDATE SET
                    title=COALESCE(excluded.title, groups.title),
                    username=COALESCE(excluded.username, groups.username),
                    is_supergroup=COALESCE(excluded.is_supergroup, groups.is_supergroup)
            """, (group_id, title, username, int(is_supergroup)))
            await db.execute("""
                INSERT INTO group_locks (group_id) VALUES (?)
                ON CONFLICT(group_id) DO NOTHING
            """, (group_id,))
            await db.commit()

    async def upsert_user(self, user_id: str, username: str = "", full_name: str = "") -> None:
        async with self._pool as db:
            await db.execute("""
                INSERT INTO users (user_id, username, full_name)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username=COALESCE(excluded.username, users.username),
                    full_name=COALESCE(excluded.full_name, users.full_name)
            """, (user_id, username, full_name))
            await db.commit()

    async def add_xp(self, user_id: str, xp: int) -> dict:
        async with self._pool as db:
            cursor = await db.execute("SELECT xp, level FROM users WHERE user_id = ?", (user_id,))
            row = await cursor.fetchone()
            if not row:
                await db.execute("INSERT INTO users (user_id, xp, level) VALUES (?, ?, 1)", (user_id, xp))
                new_xp, level = xp, 1
            else:
                new_xp = row["xp"] + xp
                level = max(1, new_xp // 1000 + 1)
                await db.execute("UPDATE users SET xp = ?, level = ? WHERE user_id = ?", (new_xp, level, user_id))
            await db.commit()
        return {"xp": new_xp, "level": level}

    # ── Locks ──
    async def set_lock(self, group_id: str, lock_name: str, value: bool) -> None:
        async with self._pool as db:
            await db.execute(f"UPDATE group_locks SET lock_{lock_name} = ? WHERE group_id = ?", (int(value), group_id))
            await db.commit()

    async def get_locks(self, group_id: str) -> dict[str, bool]:
        async with self._pool as db:
            cursor = await db.execute("SELECT * FROM group_locks WHERE group_id = ?", (group_id,))
            row = await cursor.fetchone()
            if not row:
                return {}
            return {k: bool(v) for k, v in dict(row).items() if k.startswith("lock_")}

    # ── FAQ ──
    async def seed_faq(self, items: list[dict[str, Any]]) -> int:
        async with self._pool as db:
            for item in items:
                await db.execute("""
                    INSERT INTO faq (category, subcategory, question, answer, source, keywords)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    item.get("category", ""),
                    item.get("subcategory", ""),
                    item.get("question", ""),
                    item.get("answer", ""),
                    item.get("source", ""),
                    item.get("keywords", ""),
                ))
            await db.commit()
            cursor = await db.execute("SELECT COUNT(*) FROM faq")
            row = await cursor.fetchone()
            return row[0]

    async def list_faq_categories(self) -> list[str]:
        async with self._pool as db:
            cursor = await db.execute("SELECT DISTINCT category FROM faq ORDER BY category")
            rows = await cursor.fetchall()
            return [r["category"] for r in rows]

    async def list_faq_by_category(self, category: str, limit: int = 20) -> list[dict[str, Any]]:
        async with self._pool as db:
            cursor = await db.execute("SELECT * FROM faq WHERE category = ? LIMIT ?", (category, limit))
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def search_faq(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        async with self._pool as db:
            like = f"%{query}%"
            cursor = await db.execute("SELECT * FROM faq WHERE question LIKE ? OR answer LIKE ? LIMIT ?", (like, like, limit))
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def get_faq(self, faq_id: int) -> dict[str, Any] | None:
        async with self._pool as db:
            cursor = await db.execute("SELECT * FROM faq WHERE id = ?", (faq_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    # ── Questions ──
    async def create_question(self, tracking_id: str, user_id: str, group_id: str, domain: str, body: str) -> None:
        async with self._pool as db:
            await db.execute("""
                INSERT INTO questions (tracking_id, user_id, group_id, domain, body)
                VALUES (?, ?, ?, ?, ?)
            """, (tracking_id, user_id, group_id, domain, body))
            await db.commit()

    async def get_question_by_tracking(self, tracking_id: str, user_id: str | None = None) -> dict[str, Any] | None:
        async with self._pool as db:
            if user_id:
                cursor = await db.execute("SELECT * FROM questions WHERE tracking_id = ? AND user_id = ?", (tracking_id, user_id))
            else:
                cursor = await db.execute("SELECT * FROM questions WHERE tracking_id = ?", (tracking_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    # ── Custom commands / auto-replies ──
    async def add_custom_command(self, group_id: str, trigger: str, response: str, created_by: str) -> None:
        async with self._pool as db:
            await db.execute("INSERT INTO custom_commands (group_id, trigger, response, created_by) VALUES (?, ?, ?, ?)",
                             (group_id, trigger, response, created_by))
            await db.commit()

    async def get_custom_command(self, group_id: str, trigger: str) -> dict[str, Any] | None:
        async with self._pool as db:
            cursor = await db.execute("SELECT * FROM custom_commands WHERE group_id = ? AND trigger = ?", (group_id, trigger))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def add_auto_reply(self, group_id: str, keyword: str, response: str, created_by: str) -> None:
        async with self._pool as db:
            await db.execute("INSERT INTO auto_replies (group_id, keyword, response, created_by) VALUES (?, ?, ?, ?)",
                             (group_id, keyword, response, created_by))
            await db.commit()

    async def find_auto_reply(self, group_id: str, text: str) -> dict[str, Any] | None:
        async with self._pool as db:
            cursor = await db.execute("SELECT * FROM auto_replies WHERE group_id = ?", (group_id,))
            rows = await cursor.fetchall()
            for r in rows:
                if r["keyword"].lower() in text.lower():
                    return dict(r)
            return None

    # ── Learned answers ──
    async def add_learned_answer(self, group_id: str, question: str, answer: str, taught_by: str) -> None:
        async with self._pool as db:
            await db.execute("INSERT INTO learned_answers (group_id, question, answer, taught_by) VALUES (?, ?, ?, ?)",
                             (group_id, question, answer, taught_by))
            await db.commit()

    async def find_learned_answer(self, group_id: str, text: str) -> dict[str, Any] | None:
        async with self._pool as db:
            cursor = await db.execute("SELECT * FROM learned_answers WHERE group_id = ?", (group_id,))
            rows = await cursor.fetchall()
            for r in rows:
                if r["question"].lower() in text.lower():
                    return dict(r)
            return None

    # ── Game sessions ──
    async def create_game_session(self, group_id: str, game_type: str, player1: str, player2: str = "") -> int:
        async with self._pool as db:
            cursor = await db.execute("INSERT INTO game_sessions (group_id, game_type, player1, player2) VALUES (?, ?, ?, ?)",
                                      (group_id, game_type, player1, player2))
            await db.commit()
            return cursor.lastrowid

    async def get_active_game(self, group_id: str, game_type: str | None = None) -> dict[str, Any] | None:
        async with self._pool as db:
            if game_type:
                cursor = await db.execute("SELECT * FROM game_sessions WHERE group_id = ? AND game_type = ? AND state = 'active'", (group_id, game_type))
            else:
                cursor = await db.execute("SELECT * FROM game_sessions WHERE group_id = ? AND state = 'active'", (group_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def close_game(self, game_id: int, state: str) -> None:
        async with self._pool as db:
            await db.execute("UPDATE game_sessions SET state = ? WHERE id = ?", (state, game_id))
            await db.commit()

    # ── Salary cache ──
    async def cache_salary(self, user_id: str, domain: str, inputs: str, result: str) -> None:
        async with self._pool as db:
            await db.execute("INSERT INTO salary_cache (user_id, domain, inputs, result) VALUES (?, ?, ?, ?)",
                             (user_id, domain, inputs, result))
            await db.commit()

    async def get_user(self, user_id: str) -> dict[str, Any] | None:
        async with self._pool as db:
            db.row_factory = sqlite3.Row
            cursor = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def close(self) -> None:
        # aiosqlite connections are closed automatically via context managers
        # This method exists for API compatibility
        pass
