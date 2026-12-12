"""
main.py — Robika University Bot entry point.

Runs the Rubika bot with all integrated features:
- FAQ (browse/search)
- Salary calculation (faculty & staff)
- Question submission & tracking
- Group locks
- Leveling / XP
- Games (RPS, Dice, Tic-Tac-Toe, Guess)
- Custom commands
- Auto-replies
- Learned answers
- AI fallback
- Admin panel

Run:
    python app/main.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from pathlib import Path

# Ensure project root on path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import settings
from app.db.database import Database
from app.handlers import BotHandlers
from app.keyboards import main_menu_keyboard
from app.middleware import rate_limiter, flood_limiter
from app.platforms.rubika_adapter import RubikaAdapter
from app.services.faq_service import FAQService
from app.utils.ai import AIClient
from app.utils.logger import get_logger

logger = get_logger("main")


def is_admin(user_id: str, object_guid: str | None = None) -> bool:
    """Check if user is an admin (by ID or group creator logic)."""
    admin_ids = {str(a) for a in settings.admin_ids}
    if user_id in admin_ids:
        return True
    # In real deployment, also check group creator via Rubika API
    return False


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # ── Initialize database ──────────────────────────────────────────
    db = Database(settings.db_path, encryption_key=settings.db_encryption_key)
    await db.init()

    # ── Seed FAQ from RAG into database ──────────────────────────────
    rag_dir = settings.rag_dir
    faq_service = FAQService(rag_dir, db=db)
    seeded = await faq_service.seed_to_db()
    logger.info("FAQ seeded: %d items", seeded)

    # ── AI client ────────────────────────────────────────────────────
    ai = AIClient(provider=settings.ai_provider,
                  api_key=settings.ai_api_key,
                  model=settings.ai_model)

    # ── Rubika adapter ───────────────────────────────────────────────
    bot = RubikaAdapter(token=settings.rubika_token, secret=settings.rubika_secret)

    # ── Handlers ─────────────────────────────────────────────────────
    handlers = BotHandlers(bot=bot, db=db, faq=faq_service, ai=ai, is_admin=is_admin)
    handlers.register()

    logger.info("Robika University Bot starting...")
    if bot.is_available():
        logger.info("Real Rubika adapter active — connecting to Rubika API")
    else:
        logger.warning("Rubika adapter in STUB mode — no real connection. "
                       "Install rubpy and set RUBIKA_TOKEN for real use.")

    await bot.run_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception:
        logger.exception("Fatal error")
        sys.exit(1)
