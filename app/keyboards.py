"""
keyboards.py — Inline keyboard builders for Rubika bot.

Returns keyboard structures compatible with rubpy send_message(keyboard=...).
Each button is {"text": "...", "data": "callback_data"} or
{"text": "...", "url": "https://..."}.
"""
from __future__ import annotations

from typing import Any


def main_menu_keyboard() -> list[list[dict[str, Any]]]:
    return [
        [{"text": "📚 سوالات متداول (FAQ)", "data": "faq:menu"},
         {"text": "💼 محاسبه حقوق", "data": "salary:menu"}],
        [{"text": "📝 ثبت سؤال", "data": "question:start"},
         {"text": "🎮 بازی و سرگرمی", "data": "game:menu"}],
        [{"text": "🔒 مدیریت قفل‌ها", "data": "lock:menu"},
         {"text": "📊 سطح وExperience", "data": "level:menu"}],
        [{"text": "ℝ️ دستورات سفارشی", "data": "cmd:menu"},
         {"text": "❓ راهنما", "data": "help:menu"}],
    ]


def faq_sections_keyboard(sections: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    rows = []
    for s in sections:
        rows.append([{"text": s["title"], "data": f"faq:sec:{s['key']}"}])
    rows.append([{"text": "🔍 جستجو در سوالات", "data": "faq:search"}])
    rows.append([{"text": "🔙 منوی اصلی", "data": "main:menu"}])
    return rows


def faq_subsections_keyboard(subsections: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    rows = []
    for sub in subsections:
        rows.append([{"text": sub["title"], "data": f"faq:sub:{sub['key']}"}])
    rows.append([{"text": "🔙 به بخش‌ها", "data": "faq:menu"}])
    rows.append([{"text": "🔙 منوی اصلی", "data": "main:menu"}])
    return rows


def faq_questions_keyboard(questions: list[dict[str, Any]],
                           sub_key: str) -> list[list[dict[str, Any]]]:
    rows = []
    for q in questions:
        rows.append([{"text": f"{q['number']}. {q['question'][:40]}…",
                      "data": f"faq:q:{q['key']}"}])
    rows.append([{"text": "🔙 به زیربخش‌ها", "data": f"faq:sub:{sub_key}"}])
    rows.append([{"text": "🔙 منوی اصلی", "data": "main:menu"}])
    return rows


def salary_menu_keyboard() -> list[list[dict[str, Any]]]:
    return [
        [{"text": "👨‍🏫 حقوق هیات علمی", "data": "salary:faculty"},
         {"text": "👷 حقوق کارکنان", "data": "salary:staff"}],
        [{"text": "🔙 منوی اصلی", "data": "main:menu"}],
    ]


def faculty_ranks_keyboard(ranks: list[dict[str, str]]) -> list[list[dict[str, Any]]]:
    rows = [[{"text": r["label"], "data": f"salary:faculty:{r['key']}"}] for r in ranks]
    rows.append([{"text": "🔙 به منوی حقوق", "data": "salary:menu"}])
    return rows


def staff_degrees_keyboard(degrees: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    rows = [[{"text": d["label"], "data": f"salary:staff:{d['key']}"}] for d in degrees]
    rows.append([{"text": "🔙 به منوی حقوق", "data": "salary:menu"}])
    return rows


def staff_stages_keyboard(stages: list[dict[str, str]]) -> list[list[dict[str, Any]]]:
    rows = [[{"text": s["label"], "data": f"salary:staff:stage:{s['key']}"}] for s in stages]
    rows.append([{"text": "🔙 به لیست مدرک‌ها", "data": "salary:staff"}])
    return rows


def question_domain_keyboard() -> list[list[dict[str, Any]]]:
    domains = [
        ("کارگزینی غیرهیات علمی", "non-faculty"),
        ("کارگزینی هیئت علمی", "faculty"),
        ("امور بازنشستگی", "retirement"),
        ("امور رفاه", "welfare"),
        ("حضور و غیاب", "attendance"),
    ]
    rows = [[{"text": label, "data": f"question:domain:{code}"}] for label, code in domains]
    rows.append([{"text": "🔙 منوی اصلی", "data": "main:menu"}])
    return rows


def lock_menu_keyboard(locks: dict[str, bool]) -> list[list[dict[str, Any]]]:
    lock_items = [
        ("forward", "فörward"), ("link", "لینک"), ("mention", "منشن"),
        ("photo", "تصویر"), ("video", "ویدیو"), ("file", "فایل"),
        ("sticker", "استیکر"), ("voice", "ویس"), ("game", "بازی"),
    ]
    rows = []
    for lock_name, label in lock_items:
        state = "✅" if locks.get(f"lock_{lock_name}", False) else "❌"
        rows.append([{"text": f"{state} {label}", "data": f"lock:toggle:{lock_name}"}])
    rows.append([{"text": "🔙 منوی اصلی", "data": "main:menu"}])
    return rows


def game_menu_keyboard() -> list[list[dict[str, Any]]]:
    return [
        [{"text": "✂️ Sang-Kaghaz-Gheychi", "data": "game:rps"},
         {"text": "🎲 تاس", "data": "game:dice"}],
        [{"text": "❌⭕ Tic-Tac-Toe", "data": "game:ttt"},
         {"text": "🎯 حدس عدد", "data": "game:guess"}],
        [{"text": "🔙 منوی اصلی", "data": "main:menu"}],
    ]


def level_keyboard() -> list[list[dict[str, Any]]]:
    return [
        [{"text": "📊 من deducedly سطح من", "data": "level:me"}],
        [{"text": "🏆 جدول برترین‌ها", "data": "level:top"}],
        [{"text": "🔙 منوی اصلی", "data": "main:menu"}],
    ]


def admin_menu_keyboard() -> list[list[dict[str, Any]]]:
    return [
        [{"text": "👥 مدیریت گروه", "data": "admin:group"},
         {"text": "🤖 وضعیت ربات", "data": "admin:status"}],
        [{"text": "📊 آمار استفاده", "data": "admin:stats"},
         {"text": "⚙️ تنظیمات", "data": "admin:settings"}],
        [{"text": "🔙 منوی اصلی", "data": "main:menu"}],
    ]
