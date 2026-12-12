"""
config.py — Central configuration for Robika Smart Helpdesk (Rubika edition).

All configuration comes from environment variables.
"""
from __future__ import annotations
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

BASE_DIR = Path(__file__).resolve().parent.parent


def _parse_admin_ids(raw: str) -> list[int]:
    if not raw.strip():
        return []
    return [int(x.strip()) for x in raw.split(",") if x.strip()]


@dataclass
class Settings:
    # Rubika
    rubika_token: str = field(default_factory=lambda: os.getenv("RUBIKA_TOKEN", ""))
    rubika_secret: str = field(default_factory=lambda: os.getenv("RUBIKA_SECRET", ""))

    # AI (OpenRouter or local)
    ai_provider: str = field(default_factory=lambda: os.getenv("AI_PROVIDER", "openrouter"))
    ai_api_key: str = field(default_factory=lambda: os.getenv("AI_API_KEY", ""))
    ai_model: str = field(default_factory=lambda: os.getenv("AI_MODEL", "gemma-3-27b-it"))

    # Admin
    admin_ids: list[int] = field(default_factory=lambda: _parse_admin_ids(os.getenv("ADMIN_IDS", "")))

    # DB
    db_path: Path = field(default_factory=lambda: BASE_DIR / os.getenv("DB_PATH", "data/helpdesk.db"))

    # RAG
    rag_dir: Path = field(default_factory=lambda: BASE_DIR / os.getenv("RAG_DIR", "RAG"))

    # Security
    max_message_length: int = field(default_factory=lambda: int(os.getenv("MAX_MESSAGE_LENGTH", "4096")))
    rate_limit_per_minute: int = field(default_factory=lambda: max(1, min(120, int(os.getenv("RATE_LIMIT_PER_MINUTE", "30")))))
    flood_limit_per_second: int = field(default_factory=lambda: int(os.getenv("FLOOD_LIMIT_PER_SECOND", "5")))

    # Group management
    lock_all: bool = field(default_factory=lambda: os.getenv("LOCK_ALL", "false").lower() == "true")
    anti_flood_enabled: bool = field(default_factory=lambda: os.getenv("ANTI_FLOOD_ENABLED", "true").lower() == "true")
    anti_spam_enabled: bool = field(default_factory=lambda: os.getenv("ANTI_SPAM_ENABLED", "true").lower() == "true")

    # Leveling
    leveling_enabled: bool = field(default_factory=lambda: os.getenv("LEVELING_ENABLED", "true").lower() == "true")
    xp_per_message: int = field(default_factory=lambda: int(os.getenv("XP_PER_MESSAGE", "5")))

    # Encryption
    db_encryption_key: str = field(default_factory=lambda: os.getenv("DATABASE_ENCRYPTION_KEY", ""))

    # Bot behavior
    learn_answers: bool = field(default_factory=lambda: os.getenv("LEARN_ANSWERS", "true").lower() == "true")
    auto_reply_faq: bool = field(default_factory=lambda: os.getenv("AUTO_REPLY_FAQ", "true").lower() == "true")


settings = Settings()
