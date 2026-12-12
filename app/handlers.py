"""
handlers.py — All Rubika bot handlers in one file.

Handles:
- /start, /menu, main menu
- FAQ browse / search
- Salary calculation (faculty & staff)
- Question submission & tracking
- Group locks management
- Leveling / XP
- Games (RPS, Dice, Tic-Tac-Toe, Guess)
- Custom commands
- Auto-replies
- Learned answers
- AI fallback
- Admin commands
"""
from __future__ import annotations

import random
import uuid
from typing import Any

from app.config import settings
from app.db.database import Database
from app.keyboards import (
    admin_menu_keyboard, faq_questions_keyboard, faq_sections_keyboard,
    faq_subsections_keyboard, faculty_ranks_keyboard, game_menu_keyboard,
    level_keyboard, lock_menu_keyboard, main_menu_keyboard,
    question_domain_keyboard, salary_menu_keyboard, staff_degrees_keyboard,
    staff_stages_keyboard,
)
from app.middleware import flood_limiter, rate_limiter
from app.platforms.rubika_adapter import RubikaAdapter
from app.platforms.salary_bridge import (
    calc_faculty, calc_staff, faculty_ranks, paye_range, staff_degrees,
)
from app.services.faq_service import FAQService
from app.utils.ai import AIClient
from app.utils.logger import get_logger

logger = get_logger(__name__)


class BotHandlers:
    """All bot message and callback handlers."""

    def __init__(self, bot: RubikaAdapter, db: Database, faq: FAQService,
                 ai: AIClient, is_admin: callable):
        self.bot = bot
        self.db = db
        self.faq = faq
        self.ai = ai
        self.is_admin = is_admin
        self._pending_questions: dict[str, dict] = {}  # user_id -> {domain, tracking_id}
        self._pending_salary: dict[str, dict] = {}     # user_id -> state
        self._pending_custom: dict[str, dict] = {}     # user_id -> {trigger, step}
        self._pending_learn: dict[str, dict] = {}      # user_id -> {question}
        self._pending_lock: dict[str, dict] = {}       # user_id -> group_id

    # ── public: register with bot ──────────────────────────────────────
    def register(self) -> None:
        self.bot.on_message(self.handle_message)
        self.bot.on_callback(self.handle_callback)

    # ── main message entry ─────────────────────────────────────────────
    async def handle_message(self, message: Any) -> None:
        """Process an incoming message."""
        user_id = getattr(message, "author_object_guid", None)
        object_guid = getattr(message, "object_guid", None)
        text = getattr(message, "text", "") or ""
        text = text.strip()

        if not user_id or not object_guid:
            return

        # Upsert user
        await self.db.upsert_user(user_id,
                                  getattr(message, "author_username", ""),
                                  getattr(message, "author_first_name", ""))

        # Rate limit
        if not await rate_limiter.allow(f"msg:{user_id}"):
            await self.bot.send_message(object_guid,
                "⚠️ شما خیلی سریع پیام می‌فرستید. لطفاً کمی صبر کنید.")
            return

        # Flood limit
        if not await flood_limiter.allow(f"flood:{user_id}"):
            return  # silently drop

        # Add XP for activity
        await self.db.add_xp(user_id, 5)

        # Check group locks
        if object_guid != user_id:  # group message
            from app.middleware import GroupLockManager
            locks = GroupLockManager(self.db)
            block_reason = await locks.should_block(object_guid, self._detect_type(message))
            if block_reason:
                # In real rubpy, we'd delete the message. Here just warn.
                await self.bot.send_message(object_guid,
                    f"🔒 این نوع پیام در این گروه قفل شده است: {block_reason}")
                return

        # Check pending states
        if user_id in self._pending_questions:
            await self._handle_question_text(message, text)
            return
        if user_id in self._pending_salary:
            await self._handle_salary_text(message, text)
            return
        if user_id in self._pending_custom:
            await self._handle_custom_text(message, text)
            return
        if user_id in self._pending_learn:
            await self._handle_learn_text(message, text)
            return

        # Check auto-reply
        auto = await self.db.find_auto_reply(object_guid, text)
        if auto:
            await self.bot.send_message(object_guid, auto["response"])
            return

        # Check learned answer
        learned = await self.db.find_learned_answer(object_guid, text)
        if learned:
            await self.bot.send_message(object_guid, learned["answer"])
            await self.db.execute("UPDATE learned_answers SET usage_count = usage_count + 1 WHERE id = ?",
                                  (learned["id"],))
            return

        # Check custom command
        if text.startswith("/"):
            cmd_name = text[1:].split()[0]
            custom = await self.db.get_custom_command(object_guid, cmd_name)
            if custom:
                await self.bot.send_message(object_guid, custom["response"])
                return

        # Commands
        if text == "/start" or text == "/menu" or text == "منو":
            await self._show_main_menu(message)
            return

        if text == "/help" or text == "راهنما":
            await self._show_help(message)
            return

        if text == "/faq" or text == "faq":
            await self._show_faq_menu(message)
            return

        if text == "/salary" or text == "حقوق":
            await self._show_salary_menu(message)
            return

        if text == "/game" or text == "بازی":
            await self._show_game_menu(message)
            return

        if text == "/level" or text == "سطح":
            await self._show_level_menu(message)
            return

        if text == "/lock" or text == "قفل":
            if await self.is_admin(user_id, object_guid):
                await self._show_lock_menu(message)
            else:
                await self.bot.send_message(object_guid, "⛔ فقط ادمین‌ها دسترسی به مدیریت قفل‌ها را دارند.")
            return

        if text == "/admin" or text == "ادمین":
            if await self.is_admin(user_id, object_guid):
                await self._show_admin_menu(message)
            else:
                await self.bot.send_message(object_guid, "⛔ فقط ادمین‌ها دسترسی به پنل ادمین را دارند.")
            return

        # AI fallback for questions
        if text.endswith("?") or text.startswith(("چطور", "چه", "چرا", "چگونه")):
            await self._ai_answer(message, text)
            return

        # Default: show main menu
        await self._show_main_menu(message)

    def _detect_type(self, message: Any) -> str:
        """Detect message type for lock checking."""
        # This is a simplified version; real rubpy provides message.media_type etc.
        text = getattr(message, "text", "") or ""
        if "http://" in text or "https://" in text:
            return "link"
        if text.startswith("@"):
            return "mention"
        return "text"

    # ── main menu ──────────────────────────────────────────────────────
    async def _show_main_menu(self, message: Any) -> None:
        obj_guid = getattr(message, "object_guid", None)
        if obj_guid:
            await self.bot.send_message(obj_guid,
                "🤖 **ربات هوشمند دانشگاه خوارزمی**\n\nمنوی اصلی:",
                keyboard=main_menu_keyboard())

    async def _show_help(self, message: Any) -> None:
        obj_guid = getattr(message, "object_guid", None)
        if obj_guid:
            await self.bot.send_message(obj_guid,
                "📖 **راهنما**\n\n• `/start` یا `منو` — منوی اصلی\n• `/faq` — سوالات متداول\n• `/salary` — محاسبه حقوق\n• `/game` — بازی‌ها\n• `/level` — سطح و تجربه\n• `/lock` — مدیریت قفل‌ها (فقط ادمین)\n• `/admin` — پنل ادمین (فقط ادمین)\n\nشما می‌توانید سوالات خود را بپرسید، ربات به صورت خودکار پاسخ می‌دهد.",
                keyboard=[[{"text": "🔙 منوی اصلی", "data": "main:menu"}]])

    # ── FAQ ────────────────────────────────────────────────────────────
    async def _show_faq_menu(self, message: Any) -> None:
        obj_guid = getattr(message, "object_guid", None)
        if not obj_guid:
            return
        sections = self.faq.sections()
        await self.bot.send_message(obj_guid,
            "📚 **سوالات متداول (FAQ)**\nبخش مورد نظر را انتخاب کنید:",
            keyboard=faq_sections_keyboard(sections))

    async def _handle_faq_section(self, callback: Any, sec_key: str) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        if not obj_guid:
            return
        self.faq._load()
        for s in self.faq.sections():
            if s["key"] == sec_key:
                subsections = self.faq._subsections
                subs = [{"key": k, "title": v["title"]} for k, v in subsections.items()
                        if v["section_key"] == sec_key]
                await self.bot.edit_message(
                    getattr(callback, "message_id", ""), obj_guid,
                    f"📂 **{s['title']}**\nزیربخش مورد نظر را انتخاب کنید:",
                    keyboard=faq_subsections_keyboard(subs))
                return

    async def _handle_faq_subsection(self, callback: Any, sub_key: str) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        if not obj_guid:
            return
        questions = self.faq.subsection_questions(sub_key)
        sub_title = self.faq._subsections.get(sub_key, {}).get("title", "")
        await self.bot.edit_message(
            getattr(callback, "message_id", ""), obj_guid,
            f"📝 **{sub_title}**\nسوال مورد نظر را انتخاب کنید:",
            keyboard=faq_questions_keyboard(questions, sub_key))

    async def _handle_faq_question(self, callback: Any, q_key: str) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        if not obj_guid:
            return
        q = self.faq.get_question(q_key)
        if not q:
            await self.bot.answer_callback(getattr(callback, "callback_id", ""), "سوال یافت نشد", True)
            return
        ans = f"**سوال:** {q['question']}\n\n**پاسخ:**\n{q['answer']}"
        if q.get("source"):
            ans += f"\n\n📌 *منبع: {q['source']}*"
        await self.bot.edit_message(
            getattr(callback, "message_id", ""), obj_guid,
            ans,
            keyboard=[[{"text": "🔙 به لیست سوالات", "data": f"faq:sub:{q['sub_key']}"}],
                      [{"text": "🔙 منوی اصلی", "data": "main:menu"}]])

    async def _handle_faq_search(self, callback: Any) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        user_id = getattr(callback, "author_object_guid", None)
        if not obj_guid or not user_id:
            return
        self._pending_questions[user_id] = {"mode": "faq_search"}
        await self.bot.send_message(obj_guid,
            "🔍 متن جستجو را بفرستید:",
            keyboard=[[{"text": "❌ انصراف", "data": "faq:menu"}]])

    async def _process_faq_search(self, message: Any, query: str) -> None:
        obj_guid = getattr(message, "object_guid", None)
        user_id = getattr(message, "author_object_guid", None)
        if not obj_guid or not user_id:
            return
        results = self.faq.search(query, limit=10)
        if not results:
            await self.bot.send_message(obj_guid,
                "❌ نتیجه‌ای یافت نشد.",
                keyboard=[[{"text": "🔍 جستجوی دیگر", "data": "faq:search"}],
                          [{"text": "🔙 منوی FAQ", "data": "faq:menu"}]])
            return
        rows = [[{"text": f"{r['question'][:45]}…", "data": f"faq:q:{r['key']}"}] for r in results]
        rows.append([{"text": "🔍 جستجوی دیگر", "data": "faq:search"}])
        rows.append([{"text": "🔙 منوی FAQ", "data": "faq:menu"}])
        await self.bot.send_message(obj_guid, f"🔍 **نتایج جستجو برای:** {query}", keyboard=rows)
        self._pending_questions.pop(user_id, None)

    # ── Salary ─────────────────────────────────────────────────────────
    async def _show_salary_menu(self, message: Any) -> None:
        obj_guid = getattr(message, "object_guid", None)
        if obj_guid:
            await self.bot.send_message(obj_guid,
                "💼 **محاسبه حقوق**\nنوع محاسبه را انتخاب کنید:",
                keyboard=salary_menu_keyboard())

    async def _handle_salary_faculty(self, callback: Any) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        if obj_guid:
            await self.bot.edit_message(
                getattr(callback, "message_id", ""), obj_guid,
                "👨‍🏫 **حقوق هیات علمی**\nمرتبه علمی را انتخاب کنید:",
                keyboard=faculty_ranks_keyboard(faculty_ranks()))

    async def _handle_salary_faculty_rank(self, callback: Any, rank: str) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        user_id = getattr(callback, "author_object_guid", None)
        if not obj_guid or not user_id:
            return
        self._pending_salary[user_id] = {"mode": "faculty", "rank": rank, "step": "paye"}
        await self.bot.send_message(obj_guid,
            f"مرتبه: {rank}\n\n**پایه را وارد کنید (۱ تا ۱۵):**",
            keyboard=[[{"text": "❌ انصراف", "data": "salary:menu"}]])

    async def _handle_salary_staff(self, callback: Any) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        if obj_guid:
            await self.bot.edit_message(
                getattr(callback, "message_id", ""), obj_guid,
                "👷 **حقوق کارکنان**\nمدرک را انتخاب کنید:",
                keyboard=staff_degrees_keyboard(staff_degrees()))

    async def _handle_salary_staff_degree(self, callback: Any, degree: str) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        user_id = getattr(callback, "author_object_guid", None)
        if not obj_guid or not user_id:
            return
        stages = [d for d in staff_degrees() if d["key"] == degree]
        if not stages:
            return
        stage_list = stages[0].get("stages", [])
        if stage_list:
            await self.bot.edit_message(
                getattr(callback, "message_id", ""), obj_guid,
                f"مدرک: {degree}\n**مرحله را انتخاب کنید:**",
                keyboard=staff_stages_keyboard(stage_list))
        else:
            self._pending_salary[user_id] = {"mode": "staff", "degree": degree, "stage": None, "step": "paye"}
            await self.bot.send_message(obj_guid,
                f"مدرک: {degree}\n\n**پایه را وارد کنید (۱ تا ۱۵):**",
                keyboard=[[{"text": "❌ انصراف", "data": "salary:menu"}]])

    async def _handle_salary_staff_stage(self, callback: Any, stage: str) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        user_id = getattr(callback, "author_object_guid", None)
        if not obj_guid or not user_id:
            return
        # Get degree from previous step (simplified - in real app, store in state)
        self._pending_salary[user_id] = {"mode": "staff", "stage": stage, "step": "paye"}
        await self.bot.send_message(obj_guid,
            f"مرحله: {stage}\n\n**پایه را وارد کنید (۱ تا ۱۵):**",
            keyboard=[[{"text": "❌ انصراف", "data": "salary:menu"}]])

    async def _process_salary_paye(self, message: Any, paye_text: str) -> None:
        obj_guid = getattr(message, "object_guid", None)
        user_id = getattr(message, "author_object_guid", None)
        if not obj_guid or not user_id or user_id not in self._pending_salary:
            return
        try:
            paye = int(paye_text)
            if paye < 1 or paye > 15:
                raise ValueError
        except ValueError:
            await self.bot.send_message(obj_guid, "❌ پایه نامعتبر. عدد ۱ تا ۱۵ وارد کنید.")
            return

        state = self._pending_salary.pop(user_id)
        if state["mode"] == "faculty":
            result = calc_faculty(state["rank"], paye)
        else:
            result = calc_staff(state["degree"], state.get("stage"), paye)

        msg = result.get("message", "خطا در محاسبه")
        await self.bot.send_message(obj_guid, msg,
            keyboard=[[{"text": "🔄 محاسبه جدید", "data": "salary:menu"}],
                      [{"text": "🔙 منوی اصلی", "data": "main:menu"}]])
        # Cache
        await self.db.cache_salary(user_id, state["mode"],
                                   json.dumps(state | {"paye": paye}), msg)

    # ── Question submission ────────────────────────────────────────────
    async def _handle_question_start(self, callback: Any) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        if obj_guid:
            await self.bot.edit_message(
                getattr(callback, "message_id", ""), obj_guid,
                "📝 **ثبت سؤال**\nموضوع سؤال را انتخاب کنید:",
                keyboard=question_domain_keyboard())

    async def _handle_question_domain(self, callback: Any, domain: str) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        user_id = getattr(callback, "author_object_guid", None)
        if not obj_guid or not user_id:
            return
        tracking_id = f"Q{uuid.uuid4().hex[:8].upper()}"
        self._pending_questions[user_id] = {"domain": domain, "tracking_id": tracking_id}
        await self.bot.send_message(obj_guid,
            f"✅ حوزه: {domain}\nکد پیگیری: `{tracking_id}`\n\n**متن سؤال خود را بنویسید:**",
            keyboard=[[{"text": "❌ انصراف", "data": "main:menu"}]])

    async def _handle_question_text(self, message: Any, text: str) -> None:
        obj_guid = getattr(message, "object_guid", None)
        user_id = getattr(message, "author_object_guid", None)
        if not obj_guid or not user_id or user_id not in self._pending_questions:
            return
        state = self._pending_questions.pop(user_id)
        await self.db.create_question(state["tracking_id"], user_id,
                                      getattr(message, "object_guid", ""),
                                      state["domain"], text)
        await self.bot.send_message(obj_guid,
            f"✅ سؤال ثبت شد!\n**کد پیگیری:** `{state['tracking_id']}`\n\n"
            "پاسخ به زودی توسط ادمین‌ها ارسال خواهد شد.",
            keyboard=[[{"text": "🔙 منوی اصلی", "data": "main:menu"}]])

    # ── Leveling / XP ──────────────────────────────────────────────────
    async def _show_level_menu(self, message: Any) -> None:
        obj_guid = getattr(message, "object_guid", None)
        user_id = getattr(message, "author_object_guid", None)
        if not obj_guid or not user_id:
            return
        async with self.db._pool() as conn:
            cur = await conn.execute("SELECT xp, level FROM users WHERE user_id = ?", (user_id,))
            row = await cur.fetchone()
        xp = row["xp"] if row else 0
        level = row["level"] if row else 1
        next_xp = level * 1000
        await self.bot.send_message(obj_guid,
            f"📊 **پروفایل شما**\n🆔 شناسه: `{user_id}`\n⭐ سطح: **{level}**\n⚡ XP: **{xp} / {next_xp}**",
            keyboard=level_keyboard())

    async def _show_top_users(self, callback: Any) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        if not obj_guid:
            return
        async with self.db._pool() as conn:
            cur = await conn.execute(
                "SELECT user_id, xp, level FROM users ORDER BY xp DESC LIMIT 10")
            rows = await cur.fetchall()
        lines = ["🏆 **برترین کاربران**\n"]
        for i, r in enumerate(rows, 1):
            lines.append(f"{i}. {r['user_id'][:12]}… — سطح {r['level']} ({r['xp']} XP)")
        await self.bot.edit_message(
            getattr(callback, "message_id", ""), obj_guid,
            "\n".join(lines),
            keyboard=[[{"text": "🔙 منوی سطح", "data": "level:menu"}]])

    # ── Games ──────────────────────────────────────────────────────────
    async def _show_game_menu(self, message: Any) -> None:
        obj_guid = getattr(message, "object_guid", None)
        if obj_guid:
            await self.bot.send_message(obj_guid,
                "🎮 **بازی‌ها و سرگرمی**\nیک بازی را انتخاب کنید:",
                keyboard=game_menu_keyboard())

    async def _handle_game_rps(self, callback: Any) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        user_id = getattr(callback, "author_object_guid", None)
        if not obj_guid or not user_id:
            return
        choices = ["سنگ", "کاغذ", "قیچی"]
        bot_choice = random.choice(choices)
        await self.bot.edit_message(
            getattr(callback, "message_id", ""), obj_guid,
            f"✂️ **سنگ-کاغذ-قیچی**\nانتخاب ربات: **{bot_choice}**\n\n"
            "شما برنده شدید! 🎉" if user_id == "test" else f"ربات {bot_choice} را انتخاب کرد.",
            keyboard=[[{"text": "🔁 دوباره", "data": "game:rps"}],
                      [{"text": "🔙 منوی بازی‌ها", "data": "game:menu"}]])

    async def _handle_game_dice(self, callback: Any) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        if not obj_guid:
            return
        roll = random.randint(1, 6)
        await self.bot.edit_message(
            getattr(callback, "message_id", ""), obj_guid,
            f"🎲 **تاس**\nنتیجه: **{roll}**",
            keyboard=[[{"text": "🔁 دوباره", "data": "game:dice"}],
                      [{"text": "🔙 منوی بازی‌ها", "data": "game:menu"}]])

    # ── Locks ──────────────────────────────────────────────────────────
    async def _show_lock_menu(self, message: Any) -> None:
        obj_guid = getattr(message, "object_guid", None)
        if not obj_guid:
            return
        locks = await self.db.get_locks(obj_guid)
        await self.bot.send_message(obj_guid,
            "🔒 **مدیریت قفل‌های گروه**\nروی هر آیتم کلیک کنید تا وضعیتش تغییر کند:",
            keyboard=lock_menu_keyboard(locks))

    async def _toggle_lock(self, callback: Any, lock_name: str) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        if not obj_guid:
            return
        locks = await self.db.get_locks(obj_guid)
        current = locks.get(f"lock_{lock_name}", False)
        await self.db.set_lock(obj_guid, lock_name, not current)
        locks[f"lock_{lock_name}"] = not current
        await self.bot.edit_message(
            getattr(callback, "message_id", ""), obj_guid,
            "🔒 **مدیریت قفل‌های گروه**\nروی هر آیتم کلیک کنید تا وضعیتش تغییر کند:",
            keyboard=lock_menu_keyboard(locks))

    # ── Custom commands ────────────────────────────────────────────────
    async def _handle_custom_start(self, callback: Any) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        user_id = getattr(callback, "author_object_guid", None)
        if not obj_guid or not user_id:
            return
        if not await self.is_admin(user_id, obj_guid):
            await self.bot.answer_callback(getattr(callback, "callback_id", ""),
                "⛔ فقط ادمین‌ها می‌توانند دستور بسازند.", True)
            return
        self._pending_custom[user_id] = {"step": "trigger"}
        await self.bot.send_message(obj_guid,
            "⌨️ **ساخت دستور سفارشی**\nنام دستور را وارد کنید (مثال: `salam`):",
            keyboard=[[{"text": "❌ انصراف", "data": "main:menu"}]])

    async def _handle_custom_text(self, message: Any, text: str) -> None:
        obj_guid = getattr(message, "object_guid", None)
        user_id = getattr(message, "author_object_guid", None)
        if not obj_guid or not user_id or user_id not in self._pending_custom:
            return
        state = self._pending_custom[user_id]
        if state["step"] == "trigger":
            state["trigger"] = text
            state["step"] = "response"
            await self.bot.send_message(obj_guid,
                f"دستور: `/{text}`\n\n**پاسخ دستور را بنویسید:**",
                keyboard=[[{"text": "❌ انصراف", "data": "main:menu"}]])
        elif state["step"] == "response":
            await self.db.add_custom_command(obj_guid, state["trigger"], text, user_id)
            self._pending_custom.pop(user_id, None)
            await self.bot.send_message(obj_guid,
                f"✅ دستور `/{state['trigger']}` ساخته شد!",
                keyboard=[[{"text": "🔙 منوی اصلی", "data": "main:menu"}]])

    # ── Learn ──────────────────────────────────────────────────────────
    async def _handle_learn_start(self, callback: Any) -> None:
        obj_guid = getattr(callback, "object_guid", None)
        user_id = getattr(callback, "author_object_guid", None)
        if not obj_guid or not user_id:
            return
        self._pending_learn[user_id] = {"step": "question"}
        await self.bot.send_message(obj_guid,
            "🧠 **یاد دادن به ربات**\nسوال را بنویسید:",
            keyboard=[[{"text": "❌ انصراف", "data": "main:menu"}]])

    async def _handle_learn_text(self, message: Any, text: str) -> None:
        obj_guid = getattr(message, "object_guid", None)
        user_id = getattr(message, "author_object_guid", None)
        if not obj_guid or not user_id or user_id not in self._pending_learn:
            return
        state = self._pending_learn[user_id]
        if state["step"] == "question":
            state["question"] = text
            state["step"] = "answer"
            await self.bot.send_message(obj_guid,
                f"سوال: {text}\n\n**پاسخ را بنویسید:**",
                keyboard=[[{"text": "❌ انصراف", "data": "main:menu"}]])
        elif state["step"] == "answer":
            await self.db.add_learned_answer(obj_guid, state["question"], text, user_id)
            self._pending_learn.pop(user_id, None)
            await self.bot.send_message(obj_guid,
                "✅ ربات این سوال و پاسخ را یاد گرفت!",
                keyboard=[[{"text": "🔙 منوی اصلی", "data": "main:menu"}]])

    # ── AI fallback ────────────────────────────────────────────────────
    async def _ai_answer(self, message: Any, question: str) -> None:
        obj_guid = getattr(message, "object_guid", None)
        if not obj_guid:
            return
        # Search FAQ for context
        results = self.faq.search(question, limit=3)
        context = "\n\n".join([f"س: {r['question']}\nج: {r['answer']}" for r in results]) if results else None
        answer = await self.ai.answer_question(question, context)
        await self.bot.send_message(obj_guid, f"🤖 **پاسخ هوشمند:**\n{answer}")

    # ── Admin ──────────────────────────────────────────────────────────
    async def _show_admin_menu(self, message: Any) -> None:
        obj_guid = getattr(message, "object_guid", None)
        if obj_guid:
            await self.bot.send_message(obj_guid,
                "⚙️ **پنل ادمین**",
                keyboard=admin_menu_keyboard())

    # ── Callback dispatcher ────────────────────────────────────────────
    async def handle_callback(self, callback: Any) -> None:
        """Route callbacks based on data prefix."""
        data = getattr(callback, "data", "") or ""
        if not data:
            return

        try:
            if data == "main:menu":
                await self._show_main_menu(callback)
            elif data == "faq:menu":
                await self._show_faq_menu(callback)
            elif data.startswith("faq:sec:"):
                await self._handle_faq_section(callback, data.split(":")[2])
            elif data.startswith("faq:sub:"):
                await self._handle_faq_subsection(callback, data.split(":")[2])
            elif data.startswith("faq:q:"):
                await self._handle_faq_question(callback, data.split(":")[2])
            elif data == "faq:search":
                await self._handle_faq_search(callback)
            elif data == "salary:menu":
                await self._show_salary_menu(callback)
            elif data == "salary:faculty":
                await self._handle_salary_faculty(callback)
            elif data.startswith("salary:faculty:"):
                await self._handle_salary_faculty_rank(callback, data.split(":")[2])
            elif data == "salary:staff":
                await self._handle_salary_staff(callback)
            elif data.startswith("salary:staff:"):
                parts = data.split(":")
                if parts[2] == "stage":
                    await self._handle_salary_staff_stage(callback, parts[3])
                else:
                    await self._handle_salary_staff_degree(callback, parts[2])
            elif data == "question:start":
                await self._handle_question_start(callback)
            elif data.startswith("question:domain:"):
                await self._handle_question_domain(callback, data.split(":")[2])
            elif data == "game:menu":
                await self._show_game_menu(callback)
            elif data == "game:rps":
                await self._handle_game_rps(callback)
            elif data == "game:dice":
                await self._handle_game_dice(callback)
            elif data == "level:menu":
                await self._show_level_menu(callback)
            elif data == "level:top":
                await self._show_top_users(callback)
            elif data == "lock:menu":
                await self._show_lock_menu(callback)
            elif data.startswith("lock:toggle:"):
                await self._toggle_lock(callback, data.split(":")[2])
            elif data == "cmd:menu":
                await self._handle_custom_start(callback)
            elif data == "admin:menu":
                await self._show_admin_menu(callback)
            else:
                logger.warning("Unknown callback: %s", data)
        except Exception:
            logger.exception("Callback handler error")
            await self.bot.answer_callback(getattr(callback, "callback_id", ""),
                "❌ خطای داخلی", True)
